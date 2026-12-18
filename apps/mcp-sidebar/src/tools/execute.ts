// execute: the model's TypeScript, its types stripped here (sucrase; never checked), run in a
// fresh code worker (execute.worker.ts, sandbox.ts) with `tools`, the other six as functions. Each
// tool call the code makes comes back here and runs as the host's call of that tool runs, within
// this call (Context.call), and the View shows each in call order. The worker is terminated when
// the code ends or the call's signal fires, so an endless loop ends with the call's 40 s. The
// answer (DEFINITIONS.execute.output) is the console's entries, the calls made and the value
// returned, all bounded to one answer of about MAX_CHARS and saying first what was left out.

import { transform } from "sucrase";
import { z } from "zod";
import { API_NAMES, DEFINITIONS, isApiName } from "../definitions";
import CodeWorker from "../execute.worker.ts?worker&inline";
import type { Done, FromCode, ToCode } from "../protocol";
import { fit, LOG_CHARS, PREFIX, pretty, SUFFIX } from "../sandbox";
import { type Answer, defineTool } from "../tool";
import View from "./Execute.svelte";

export type Output = z.output<typeof DEFINITIONS.execute.output>;

/** An answer's room: Claude takes 100,000 characters of an app tool's text. */
const MAX_CHARS = 90_000;
/** The calls an answer lists; the View shows them all. */
const MAX_CALLS = 200;
/** Room kept for the note on where the value returned was cut. */
const CUT_NOTE = 2000;

/** A tool call the code made, as the View draws it. */
export interface Inner {
  readonly tool: string;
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

/** The code as JavaScript (PREFIX, the code, SUFFIX), its types stripped: or where it fails to parse. */
export function transpile(code: string): string {
  try {
    return transform(`${PREFIX}${code}${SUFFIX}`, {
      transforms: ["typescript"],
      disableESTransforms: true,
    }).code;
  } catch (error) {
    // sucrase says where as an offset into what it parsed, `pos`, and ends its message with it.
    const why = (error instanceof Error ? error.message : String(error)).replace(
      / \(\d+:\d+\)$/,
      "",
    );
    const pos = z.object({ pos: z.int() }).safeParse(error).data?.pos;
    const at = pos === undefined ? undefined : pos - PREFIX.length;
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

/** The calls in one line, by tool in the order first called; and where any chart went. */
const called = (calls: Output["calls"]): string[] => {
  if (calls.length === 0) return [];
  const tools = new Map<string, { made: number; failed: number }>();
  for (const { tool, ok } of calls) {
    const { made, failed } = tools.get(tool) ?? { made: 0, failed: 0 };
    tools.set(tool, { made: made + 1, failed: failed + (ok ? 0 : 1) });
  }
  const each = [...tools].map(
    ([tool, { made, failed }]) =>
      `${tool} ${made === 1 ? "once" : `${String(made)} times`}${failed === 0 ? "" : ` (${String(failed)} failed)`}`,
  );
  const charts = tools.has("build_chart")
    ? "; each chart is drawn in the duckdata sidebar for the user"
    : "";
  return [`Called ${each.join(", ")}${charts}.`];
};

/** Everything the model reads before the value returned: notes, the console, the calls. */
const head = ({ notes, logs, calls }: Pick<Output, "notes" | "logs" | "calls">): string[] => [
  ...notes,
  ...logs.map(({ level, text }) => `console.${level}: ${text}`),
  ...called(calls),
];

/** The answer as the model reads it: what was left out, the console, the calls, the value. */
const text = (output: Output): string => {
  const lines = head(output);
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
    // Each call by id in the order made, and its answer once it has one.
    const made: number[] = [];
    const answered = new Map<number, Inner>();
    const calls = (): Inner[] => made.flatMap((id) => answered.get(id) ?? []);
    const listed = (inner: readonly Inner[]): Output["calls"] =>
      inner
        .slice(0, MAX_CALLS)
        .flatMap(({ tool, ms, answer }) =>
          isApiName(tool) ? [{ tool, ms, ok: !answer.isError }] : [],
        );
    const worker = new CodeWorker();
    const send = (message: ToCode): void => {
      worker.postMessage(message);
    };
    let done: Done;
    try {
      done = await new Promise<Done>((resolve, reject) => {
        // Stopped, the answer is what the code had done by then (tool.ts, Context.signal).
        signal.addEventListener(
          "abort",
          () => {
            const so = head({ notes: [], logs, calls: listed(calls()) }).join("\n");
            reject(new Error(so, { cause: signal }));
          },
          { once: true },
        );
        // An error the code's own flow did not catch (thrown in a callback), or a worker that
        // never started; prevented, so it is the answer's and not the page's console's.
        worker.addEventListener("error", (event) => {
          event.preventDefault();
          reject(new Error(`the code's worker failed: ${event.message}`));
        });
        worker.addEventListener("message", ({ data }: MessageEvent<FromCode>) => {
          if (data.kind === "done") resolve(data);
          else if (data.kind === "log") logs.push({ level: data.level, text: data.text });
          else {
            const { id, name: tool, args } = data;
            const started = performance.now();
            made.push(id);
            // `tools` has only API's names; the code could still post its own message.
            const reply: Promise<Answer> = isApiName(tool)
              ? call(tool, args)
              : Promise.resolve({
                  isError: true,
                  text: `There is no tools.${tool}: tools has ${API_NAMES.join(", ")}`,
                });
            void reply.then((answer) => {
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
    }

    const inner = calls();
    const notes = [
      ...(done.dropped > 0
        ? [
            `The console's entries past ${LOG_CHARS.toLocaleString("en-US")} characters are left out: ${count(done.dropped, "more entry", "more entries")}.`,
          ]
        : []),
      ...(made.length > inner.length
        ? [
            `${count(made.length - inner.length, "tool call was", "tool calls were")} still running when the code returned, and left out: await every call.`,
          ]
        : []),
      ...(inner.length > MAX_CALLS
        ? [`calls lists the first ${String(MAX_CALLS)} of ${count(inner.length, "call")}.`]
        : []),
    ];
    const answer = { notes, complete: notes.length === 0, logs, calls: listed(inner) };
    if (!done.ok) throw new Error([done.error, ...head(answer)].join("\n"));
    if (done.result === undefined)
      return { output: answer, shown: { calls: inner, output: answer } };
    const { value, cuts } = fit(
      done.result,
      MAX_CHARS - CUT_NOTE - [...head(answer), "Returned:"].join("\n").length,
    );
    const whole = cuts.length === 0 && value !== undefined;
    const cut = whole
      ? []
      : [
          `The value returned did not fit in one answer, so it is cut${cuts.length === 0 ? " out" : `: ${cuts.join("; ")}`}. Return less, or page through it.`.slice(
            0,
            CUT_NOTE,
          ),
        ];
    const output: Output = {
      ...answer,
      notes: [...cut, ...notes],
      complete: answer.complete && whole,
      ...(value === undefined ? {} : { result: value }),
    };
    return { output, shown: { calls: inner, output } };
  },
  text,
  View,
});
