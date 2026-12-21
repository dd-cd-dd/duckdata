// execute from the model's TypeScript to its answer, in Node: the calls the code makes, the value
// returned as JSON, the console, and where an error is. The code worker is a stand-in that runs
// sandbox.ts's `serve` in this thread.

import { afterEach, expect, test, vi } from "vite-plus/test";
import { DEFINITIONS } from "./definitions";
import type { FromCode, ToCode } from "./protocol";
import { serve } from "./sandbox";
import type { Answer, Context } from "./tool";
import execute from "./tools/execute";

/** A code worker in this thread: each side's messages reach the other a task later. */
class StandIn extends EventTarget {
  #worker: ((event: MessageEvent<ToCode>) => void)[] = [];
  #terminated = false;
  constructor() {
    super();
    serve({
      addEventListener: (_, listener) => this.#worker.push(listener),
      postMessage: (message: FromCode) => {
        setTimeout(() => {
          if (!this.#terminated) this.dispatchEvent(new MessageEvent("message", { data: message }));
        });
      },
    });
  }
  postMessage(data: ToCode): void {
    setTimeout(() => {
      if (!this.#terminated)
        for (const listener of this.#worker) listener(new MessageEvent("message", { data }));
    });
  }
  terminate(): void {
    this.#terminated = true;
  }
}
vi.stubGlobal("Worker", StandIn);
afterEach(() => {
  vi.useRealTimers();
});

/** Tools that answer from `outputs` by name, recording each call; a name not there fails. */
function tools(outputs: Record<string, unknown>) {
  const made: [string, unknown][] = [];
  const call = (name: string, args: unknown): Promise<Answer> => {
    made.push([name, args]);
    const output = outputs[name];
    return Promise.resolve(
      output === undefined
        ? { isError: true, text: `${name} failed: no such table` }
        : { isError: false, text: "", output, draw: () => () => undefined },
    );
  };
  return { made, call };
}

/** What the model reads (a thrown error as calls.svelte.ts words it) and the answer as JSON. */
async function run(code: string, context: Partial<Context> = {}) {
  const { call } = tools({});
  const answer = await execute
    .call(
      { code },
      {
        query: () => Promise.reject(new Error("execute runs no SQL")),
        signal: new AbortController().signal,
        call,
        ...context,
      },
    )
    .catch((error: unknown) => ({
      isError: true as const,
      text: `execute failed: ${error instanceof Error ? error.message : String(error)}`,
    }));
  if (answer.isError) return { text: answer.text, output: undefined };
  return { text: answer.text, output: DEFINITIONS.execute.output.parse(answer.output) };
}

test("the code calls tools in order and its value is the answer, typed as JSON", async () => {
  const { made, call } = tools({
    run_sql: { note: "1 row.", complete: true, columns: [], rows: [[42]], cut: [] },
    show_tables: { notes: [], complete: true, trees: [] },
  });
  const { text, output } = await run(
    `const { rows } = await tools.run_sql({ sql: "select 42" });
const { trees } = await tools.show_tables();
console.log("rows", rows, 2n ** 64n);
console.warn(new Error("careful"));
return { answer: rows[0]?.[0], trees, big: 2n ** 64n, nan: NaN, when: new Date(0), skipped: undefined };`,
    { call },
  );
  expect(made).toEqual([
    ["run_sql", { sql: "select 42" }],
    ["show_tables", {}],
  ]);
  expect(output?.calls.map(({ tool, made: times, failed }) => [tool, times, failed])).toEqual([
    ["run_sql", 1, 0],
    ["show_tables", 1, 0],
  ]);
  expect(output?.logs).toEqual([
    { level: "log", text: 'rows [[42]] "18446744073709551616"' },
    { level: "warn", text: "Error: careful" },
  ]);
  expect(output?.result).toEqual({
    answer: 42,
    trees: [],
    big: "18446744073709551616",
    nan: "nan",
    when: "1970-01-01T00:00:00.000Z",
  });
  expect(output?.complete).toBe(true);
  expect(text).toBe(
    [
      'console.log: rows [[42]] "18446744073709551616"',
      "console.warn: Error: careful",
      "Called run_sql once, show_tables once.",
      "Returned:",
      '{"answer":42,"trees":[],"big":"18446744073709551616","nan":"nan","when":"1970-01-01T00:00:00.000Z"}',
    ].join("\n"),
  );
});

test("a thrown error fails the call with its line, after what the code logged", async () => {
  const { text } = await run(`console.info("starting");\n\nnull.boom;`);
  expect(text).toMatch(
    /^execute failed: the code threw TypeError: Cannot read properties of null \(reading 'boom'\) \(line 3\)\nconsole\.info: starting$/,
  );
  expect((await run(`throw { why: "plain" };`)).text).toBe(
    'execute failed: the code threw {"why":"plain"}',
  );
  expect((await run("const x: = 1")).text).toBe(
    "execute failed: the code does not parse: Unexpected token at line 1:10",
  );
  // sucrase passes an import; JavaScript does not, and says so with no place.
  expect((await run("import x from 'y';\nreturn x;")).text).toMatch(
    /^execute failed: the code does not parse: SyntaxError: /,
  );
  // A thrown value is cut as a console entry is.
  const long = await run(`throw new Error("y".repeat(500000));`);
  expect(long.text).toMatch(
    /^execute failed: the code threw Error: y+…\(\+498,?007 chars\) \(line 1\)$/,
  );
  expect(
    (await run(`throw { rows: Array.from({ length: 100000 }, (_, i) => i) };`)).text.length,
  ).toBeLessThan(2100);
});
