// execute: the model's TypeScript, its types stripped here (sucrase; never checked), run in a
// fresh code worker (execute.worker.ts, sandbox.ts) with `tools`, the other six as functions. Each
// tool call the code makes comes back here and runs as the host's call of that tool runs, within
// this call (Context.call), and the View shows each in call order. When the code ends, any call
// it left running is stopped and the worker terminated; so is everything when the call's signal
// fires, so an endless loop ends with the call's 40 s. The answer (DEFINITIONS.execute.output) is
// the console's entries, the tools called and the value returned, all bounded to one answer of
// about MAX_CHARS and saying first what was left out.

import { type Transform, transform } from "sucrase";
import { z } from "zod";
import { type ApiName, API_NAMES, DEFINITIONS, isApiName } from "../definitions";
import CodeWorker from "../execute.worker.ts?worker&inline";
import type { Done, FromCode, ToCode } from "../protocol";
import { cut, fit, LOG_CHARS, LOG_ENTRY, PREFIX, pretty, SUFFIX } from "../sandbox";
import { type Answer, defineTool } from "../tool";
import View from "./Execute.svelte";

export type Output = z.output<typeof DEFINITIONS.execute.output>;

/** An answer's room: Claude takes 100,000 characters of an app tool's text. */
const MAX_CHARS = 90_000;
/** Room kept for the note on where the value returned was cut. */
const CUT_NOTE = 2000;

/** A tool call the code made, as the View draws it. */
export interface Inner {
  readonly tool: ApiName;
  readonly args: unknown;
  readonly ms: number;
  readonly answer: Answer;
}

/** What the View draws: the code, each call it made, and the answer. */
export interface Ran {
  readonly calls: readonly Inner[];
  readonly output: Output;
}

const count = (n: number, one: string, many = `${one}s`): string =>
  `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

/**
 * The code as JavaScript (`prefix`, the code, `suffix`), its types stripped (and with "imports",
 * each import a `require` of its specifier): or where it fails to parse.
 */
export function transpile(
  code: string,
  prefix = PREFIX,
  suffix = SUFFIX,
  transforms: Transform[] = ["typescript"],
): string {
  try {
    return transform(`${prefix}${code}${suffix}`, { transforms, disableESTransforms: true }).code;
  } catch (error) {
    // sucrase says where as an offset into what it parsed, `pos`, and ends its message with it.
    const why = (error instanceof Error ? error.message : String(error)).replace(
      / \(\d+:\d+\)$/,
      "",
    );
    const pos = z.object({ pos: z.int() }).safeParse(error).data?.pos;
    const at = pos === undefined ? undefined : pos - prefix.length;
    if (at === undefined) throw new Error(`the code does not parse: ${why}`, { cause: error });
    if (at >= code.length)
      throw new Error(`the code does not parse: ${why} at its end`, { cause: error });
    const before = code.slice(0, Math.max(at, 0));
    const [line, column] = [before.split("\n").length, before.length - before.lastIndexOf("\n")];
    throw new Error(`the code does not parse: ${why} at line ${String(line)}:${String(column)}`, {
      cause: error,
    });
  }
}

/** Each tool the calls ran, in the order first called: how often, how many failed, their time. */
const tally = (inner: readonly Inner[]): Output["calls"] => {
  const tools = new Map<ApiName, { made: number; failed: number; ms: number }>();
  for (const { tool, ms, answer } of inner) {
    const { made, failed, ms: spent } = tools.get(tool) ?? { made: 0, failed: 0, ms: 0 };
    tools.set(tool, { made: made + 1, failed: failed + (answer.isError ? 1 : 0), ms: spent + ms });
  }
  return [...tools].map(([tool, totals]) => ({ tool, ...totals }));
};

/**
 * The calls in one line, and where the charts they drew are: in the sidebar once execute answers,
 * and nowhere if it failed (the sidebar then shows only why).
 */
const called = (calls: Output["calls"], failed: boolean): string[] => {
  if (calls.length === 0) return [];
  const each = calls.map(
    ({ tool, made, failed: bad }) =>
      `${tool} ${made === 1 ? "once" : `${made.toLocaleString("en-US")} times`}${bad === 0 ? "" : ` (${bad.toLocaleString("en-US")} failed)`}`,
  );
  const charts = calls.find(({ tool }) => tool === "build_chart");
  const drew = charts === undefined ? 0 : charts.made - charts.failed;
  const their = drew === 1 ? "its chart is" : `its ${drew.toLocaleString("en-US")} charts are`;
  const where =
    drew === 0
      ? ""
      : failed
        ? `; as execute failed, ${their} not shown to the user`
        : `; ${their} drawn in the duckdata sidebar for the user`;
  return [`Called ${each.join(", ")}${where}.`];
};

/** Everything the model reads before the value returned: notes, the console, the calls. */
const head = (
  { notes, logs, calls }: Pick<Output, "notes" | "logs" | "calls">,
  failed: boolean,
): string[] => [
  ...notes,
  ...logs.map(({ level, text }) => `console.${level}: ${text}`),
  ...called(calls, failed),
];

/** The answer as the model reads it: what was left out, the console, the calls, the value. */
const text = (output: Output): string => {
  const lines = head(output, false);
  if (output.result === undefined) return [...lines, "Returned nothing."].join("\n");
  // run() fitted the value to this room on one line; spread over lines when that fits too.
  const room = MAX_CHARS - lines.join("\n").length;
  const shown = pretty(output.result);
  return [...lines, "Returned:", shown.length <= room ? shown : JSON.stringify(output.result)].join(
    "\n",
  );
};

export default defineTool({
  name: "execute",
  input: DEFINITIONS.execute.input,
  output: DEFINITIONS.execute.output,
  run: async ({ code }, { call, signal }) => {
    const js = transpile(code);
    signal.throwIfAborted();
    const logs: Output["logs"] = [];
    // Whether the console filled, said before the count comes with `done`.
    let full = false;
    // Each call by id in the order made, and its answer once it has one.
    const made: number[] = [];
    const answered = new Map<number, Inner>();
    const calls = (): Inner[] => made.flatMap((id) => answered.get(id) ?? []);
    // What was left out; `dropped` undefined when the code did not end, so only `full` is known.
    const notes = (dropped: number | undefined, inner: readonly Inner[]): string[] => [
      ...(full
        ? [
            `The console's entries past ${LOG_CHARS.toLocaleString("en-US")} characters are left out${dropped === undefined ? "" : `: ${count(dropped, "more entry", "more entries")}`}.`,
          ]
        : []),
      ...(made.length > inner.length
        ? [
            `${count(made.length - inner.length, "tool call was", "tool calls were")} still running when the code ended, and stopped: await every call.`,
          ]
        : []),
    ];
    // Fires when the code ends, so a call it never awaited stops rather than holding the engine.
    const ended = new AbortController();
    const worker = new CodeWorker();
    const send = (message: ToCode): void => {
      worker.postMessage(message);
    };
    let done: Done;
    try {
      done = await new Promise<Done>((resolve, reject) => {
        // Not ended by the code: the answer is why, then what the code had done by then.
        const so = (why: string | undefined): string => {
          const inner = calls();
          return [
            ...(why === undefined ? [] : [why]),
            ...head({ notes: notes(undefined, inner), logs, calls: tally(inner) }, true),
          ].join("\n");
        };
        // Stopped: why is calls.svelte.ts's to say (tool.ts, Context.signal).
        signal.addEventListener(
          "abort",
          () => {
            reject(new Error(so(undefined), { cause: signal }));
          },
          { once: true },
        );
        // An error the code's own flow did not catch (thrown in a callback), or a worker that
        // never started; prevented, so it is the answer's and not the page's console's.
        worker.addEventListener("error", (event) => {
          event.preventDefault();
          reject(new Error(so(`the code's worker failed: ${cut(event.message, LOG_ENTRY)}`)));
        });
        worker.addEventListener("message", ({ data }: MessageEvent<FromCode>) => {
          if (data.kind === "done") resolve(data);
          else if (data.kind === "log") logs.push({ level: data.level, text: data.text });
          else if (data.kind === "full") full = true;
          else {
            const { id, name: tool, args } = data;
            // `tools` has only API's names; the code could still post its own message.
            if (!isApiName(tool)) {
              send({ kind: "answer", id, ok: false, text: `There is no tools.${tool}` });
              return;
            }
            const started = performance.now();
            made.push(id);
            void call(tool, args, ended.signal).then((answer) => {
              answered.set(id, { tool, args, ms: Math.round(performance.now() - started), answer });
              send(
                answer.isError
                  ? { kind: "answer", id, ok: false, text: answer.text }
                  : { kind: "answer", id, ok: true, output: answer.output },
              );
            });
          }
        });
        send({ kind: "run", js, names: API_NAMES });
      });
    } finally {
      worker.terminate();
      ended.abort(new Error("execute's code had ended"));
    }

    const inner = calls();
    const left = notes(done.dropped, inner);
    const answer = {
      notes: left,
      complete: left.length === 0,
      logs,
      calls: tally(inner),
    };
    if (!done.ok) throw new Error([done.error, ...head(answer, true)].join("\n"));
    if (done.result === undefined)
      return { output: answer, shown: { calls: inner, output: answer } };
    // The value's room is what the rest leaves, as text and as JSON (`,"result":` besides).
    const rest = Math.max(
      [...head(answer, false), "Returned:"].join("\n").length,
      JSON.stringify(answer).length + 10,
    );
    const { value, cuts } = fit(done.result, MAX_CHARS - CUT_NOTE - rest);
    const whole = cuts.length === 0 && value !== undefined;
    const note = whole
      ? []
      : [
          `The value returned did not fit in one answer, so it is cut${cuts.length === 0 ? " out" : `: ${cuts.join("; ")}`}. Return less, or page through it.`.slice(
            0,
            CUT_NOTE,
          ),
        ];
    const output: Output = {
      ...answer,
      notes: [...note, ...answer.notes],
      complete: answer.complete && whole,
      ...(value === undefined ? {} : { result: value }),
    };
    return { output, shown: { calls: inner, output } };
  },
  text,
  View,
});
