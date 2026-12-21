// The thread HiGHS runs in. highs.ts starts it and sends it one request at a time.

import { STATUSES, type Outcome, type Reply, type Request, type SparseProgram } from "./highs";

// The parts of highs@1.16.1's own types.d.ts that are used here.

/** HiGHS's arrays-in form of a program; `sense` is 1 to minimise and -1 to maximise. */
interface ModelData extends Omit<SparseProgram, "sense"> {
  readonly sense: 1 | -1;
}
interface Model {
  readonly options: {
    set(values: Readonly<Record<string, boolean | number | string>>): unknown;
  };
  readonly info: { get(name: "primal_solution_status"): number | bigint };
  run(): { readonly modelStatus: number };
  getObjectiveValue(): number;
  getSolution(): { readonly colValue: Float64Array };
}
interface Highs {
  /** The model lives in HiGHS's own memory and is freed when the operation returns or throws. */
  withModel<T>(
    source: ModelData | { readonly format: "lp"; readonly data: string },
    operation: (model: Model) => T,
  ): T;
}
interface HighsScript {
  readonly default: (options: {
    readonly instantiateWasm: (
      imports: WebAssembly.Imports,
      receive: (instance: WebAssembly.Instance) => void,
    ) => void;
  }) => Promise<Highs>;
}
const isHighsScript = (script: unknown): script is HighsScript =>
  typeof script === "object" &&
  script !== null &&
  "default" in script &&
  typeof script.default === "function";

let highs: Highs | undefined;

async function answer(request: Request): Promise<Reply> {
  if (request.kind === "start") {
    const script: unknown = await import(/* @vite-ignore */ request.script);
    if (!isHighsScript(script)) throw new Error("its script is not the one expected");
    const { module } = request;
    // Emscripten's own way in: types.d.ts also offers `wasmModule` and `wasmBinary`, but the
    // 1.16.1 script reads neither and would fetch the file again.
    highs = await script.default({
      instantiateWasm: (imports, receive) => {
        receive(new WebAssembly.Instance(module, imports));
      },
    });
    return { kind: "started" };
  }
  if (highs === undefined) throw new Error("it was not started");
  const { program, options } = request;
  const begun = performance.now();
  const outcome = highs.withModel(
    "format" in program ? program : { ...program, sense: program.sense === "minimise" ? 1 : -1 },
    (model): Outcome => {
      model.options.set({
        output_flag: false,
        time_limit: 20,
        mip_rel_gap: 0,
        mip_abs_gap: 0,
        ...options,
      });
      const status = STATUSES[model.run().modelStatus] ?? "unknown";
      // 2 is HiGHS's "feasible": after a time limit there may be a solution or none.
      return model.info.get("primal_solution_status") === 2
        ? {
            solved: true,
            status,
            objective: model.getObjectiveValue(),
            values: model.getSolution().colValue,
            milliseconds: performance.now() - begun,
          }
        : { solved: false, status, milliseconds: performance.now() - begun };
    },
  );
  return { kind: "ended", outcome };
}

// Anything thrown ends this thread's use. HiGHS was seen to solve again after a program it rejects
// and even after a crash, but nothing promises that its memory is sound, and a new thread is cheap.
self.onmessage = async ({ data }: MessageEvent<Request>) => {
  let reply: Reply;
  try {
    reply = await answer(data);
  } catch (error: unknown) {
    reply = {
      kind: "failed",
      message:
        error instanceof WebAssembly.RuntimeError
          ? "HiGHS crashed, as it does on text that is no program and when out of memory"
          : error instanceof Error
            ? error.message
            : String(error),
    };
  }
  self.postMessage(reply);
};
