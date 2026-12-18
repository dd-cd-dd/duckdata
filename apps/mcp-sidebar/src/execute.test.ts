// execute from the model's TypeScript to its answer, in Node: transpiling and where an error is,
// the value returned as JSON, the console, the calls the code makes (and leaves running), what a
// bounded answer says, and a stopped call. The code worker is a stand-in that runs sandbox.ts's `serve` in this
// thread, so an endless loop cannot be stopped here: tests/host.ts stops one in Chromium.

import { afterEach, expect, test, vi } from "vite-plus/test";
import { DEFINITIONS } from "./definitions";
import type { FromCode, ToCode } from "./protocol";
import { fit, LOG_CHARS, MAX_CALLS, pretty, serve, toJson } from "./sandbox";
import type { Answer, Context } from "./tool";
import execute, { transpile } from "./tools/execute";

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

test("types are stripped, line numbers kept; a parse error names its line:column", () => {
  const js = transpile(
    "const n: number = 1;\ninterface A { b: string }\nreturn <T,>(x: T): T => x;",
  );
  expect(js.split("\n")).toHaveLength(5);
  expect(js).not.toMatch(/number|interface/);
  expect(() => transpile("const a = 1;\nconst b: = 2;")).toThrow(
    "the code does not parse: Unexpected token at line 2:10",
  );
  expect(() => transpile("return (1 +")).toThrow(/^the code does not parse: .* at its end$/);
});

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

test("a failed tool call rejects with its text, which the code may catch", async () => {
  const { output } = await run(
    `try { await tools.run_sql({ sql: "select * from nowhere" }); }
catch (error) { return error instanceof Error ? error.message : "?"; }`,
  );
  expect(output?.result).toBe("run_sql failed: no such table");
  expect(output?.calls.map(({ tool, made, failed }) => ({ tool, made, failed }))).toEqual([
    { tool: "run_sql", made: 1, failed: 1 },
  ]);
});

test("a chart is said to be in the sidebar only when it drew and execute answers", async () => {
  const chart = `await tools.build_chart({ sql: "select 1 as x", spec: { mark: "point" } })`;
  const { call } = tools({ build_chart: { rows: 1, columns: [], warnings: [] } });
  expect((await run(`${chart}; ${chart};`, { call })).text).toBe(
    "Called build_chart 2 times; its 2 charts are drawn in the duckdata sidebar for the user.\nReturned nothing.",
  );
  expect((await run(`${chart};\nthrow new Error("later");`, { call })).text).toBe(
    "execute failed: the code threw Error: later (line 2)\nCalled build_chart once; as execute failed, its chart is not shown to the user.",
  );
  expect((await run(`await ${chart.slice(6)}.catch(() => 0);`)).text).toBe(
    "Called build_chart once (1 failed).\nReturned nothing.",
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

test("a value JSON cannot carry fails the call by where it is", async () => {
  expect((await run("return { rows: [1, () => 2] };")).text).toBe(
    "execute failed: what the code returned is not JSON: result.rows[1] is a function; return plain data",
  );
  expect((await run("const a: { self?: unknown } = {}; a.self = a; return [a];")).text).toBe(
    "execute failed: what the code returned is not JSON: result[0].self is a cycle back to result[0]; return plain data",
  );
});

test("toJson: Cell's rules, collections, and a shared value that is no cycle", () => {
  const shared = { n: 1 };
  expect(
    toJson(
      {
        safe: 2n ** 53n - 1n,
        unsafe: -(2n ** 53n),
        inf: -Infinity,
        list: [undefined, Symbol.iterator],
        map: new Map([["a", 1]]),
        pairs: new Map([[1, "one"]]),
        set: new Set(["x"]),
        "odd key": [shared, shared],
      },
      false,
      "value",
    ),
  ).toEqual({
    safe: 9007199254740991,
    unsafe: "-9007199254740992",
    inf: "-inf",
    list: [null, "[a symbol]"],
    map: { a: 1 },
    pairs: [[1, "one"]],
    set: ["x"],
    "odd key": [{ n: 1 }, { n: 1 }],
  });
  expect(() => toJson({ "odd key": Symbol() }, true, "result")).toThrow(
    'result["odd key"] is a symbol',
  );
  expect(toJson(undefined, true, "result")).toBeUndefined();
});

test("fit keeps the start of a value that does not fit, says where, and pretty prints it", () => {
  const rows = Array.from({ length: 1000 }, (_, i) => ({ i, name: `row ${String(i)}` }));
  const { value, cuts } = fit({ total: 1000, rows }, 2000);
  expect(JSON.stringify(value).length).toBeLessThanOrEqual(2000);
  // Its rows are cut, inside the last row kept, and nothing after them is kept.
  expect(cuts).toEqual([
    "result.rows: the first 80 of 1,000 items",
    "result.rows[79].name: the first 3 of 6 characters",
  ]);
  const long = fit(["a", "x".repeat(5000), "after"], 1000);
  expect(JSON.stringify(long.value).length).toBe(1000);
  expect(long.cuts).toEqual([
    "result: the first 2 of 3 items",
    "result[1]: the first 992 of 5,000 characters",
  ]);
  // Escapes count: a cut string still fits.
  expect(JSON.stringify(fit('"\n'.repeat(100), 51).value).length).toBeLessThanOrEqual(51);
  expect(fit({ a: [1, 2] }, 100)).toEqual({ value: { a: [1, 2] }, cuts: [] });
  expect(pretty({ a: [1, 2], b: "short" })).toBe('{"a":[1,2],"b":"short"}');
  expect(pretty({ rows: rows.slice(0, 5), more: "x".repeat(80) })).toBe(
    [
      "{",
      '  "rows": [',
      ...rows.slice(0, 5).map((row, i) => `    ${JSON.stringify(row)}${i < 4 ? "," : ""}`),
      "  ],",
      `  "more": "${"x".repeat(80)}"`,
      "}",
    ].join("\n"),
  );
});

test("a value or a console past their room is cut, and the answer says so first", async () => {
  const { text, output } = await run(
    `for (let i = 0; i < 30; i++) console.log("y".repeat(3000));
return Array.from({ length: 20000 }, (_, i) => i);`,
  );
  const logged = output?.logs.map(({ text: entry }) => entry.length) ?? [];
  expect(logged.reduce((a, b) => a + b, 0)).toBeLessThan(LOG_CHARS + 200);
  expect(output?.logs[0]?.text).toMatch(/^y{2000}…\(\+1000 chars\)$/);
  expect(output?.complete).toBe(false);
  expect(output?.notes).toEqual([
    expect.stringMatching(
      /^The value returned did not fit in one answer, so it is cut: result: the first [\d,]+ of 20,000 items\. Return less, or page through it\.$/,
    ),
    "The console's entries past 20,000 characters are left out: 20 more entries.",
  ]);
  expect(text.startsWith(output?.notes.join("\n") ?? "")).toBe(true);
  expect(text.length).toBeLessThanOrEqual(90_000);
});

test("many short or empty entries spend the console's room too, and leave the value its own", async () => {
  const { text, output } = await run(
    `for (let i = 0; i < 100000; i++) console.log();
for (let i = 0; i < 30000; i++) console.log("ab");
return [1, 2, 3];`,
  );
  expect(output?.result).toEqual([1, 2, 3]);
  expect(JSON.stringify(output?.logs).length).toBeLessThanOrEqual(LOG_CHARS + 100);
  expect(output?.notes).toEqual([
    expect.stringMatching(
      /^The console's entries past 20,000 characters are left out: [\d,]+ more entries\.$/,
    ),
  ]);
  expect(text.length).toBeLessThanOrEqual(30_000);
  expect(JSON.stringify(output).length).toBeLessThanOrEqual(30_000);
});

test("calls past the limit throw where they are made, ending a loop that never awaits", async () => {
  const { made, call } = tools({
    run_sql: { note: "", complete: true, columns: [], rows: [], cut: [] },
  });
  const { text } = await run(`for (;;) tools.run_sql({ sql: "select 1" });`, { call });
  expect(made).toHaveLength(MAX_CALLS);
  expect(text).toMatch(
    /^execute failed: the code threw RangeError: the code may make 1,000 tool calls, and made more \(line 1\)\nCalled run_sql 1,000 times\.$/,
  );
});

test("a call the code never awaited is stopped when it ends, and the answer says so", async () => {
  const stops: AbortSignal[] = [];
  const call = (_: string, __: unknown, stop: AbortSignal): Promise<Answer> => {
    stops.push(stop);
    return new Promise((resolve) => {
      stop.addEventListener("abort", () => {
        resolve({ isError: true, text: "run_sql was stopped" });
      });
    });
  };
  const { output } = await run(
    `tools.run_sql({ sql: "select 1" }); await new Promise((r) => setTimeout(r, 20)); return 1;`,
    { call },
  );
  expect(stops.map(({ aborted }) => aborted)).toEqual([true]);
  expect(output?.complete).toBe(false);
  expect(output?.notes).toEqual([
    "1 tool call was still running when the code ended, and stopped: await every call.",
  ]);
});

test("a call stopped part way says what the code had done by then", async () => {
  const controller = new AbortController();
  const { call } = tools({ ls_docs: { missing: [], blocks: [] } });
  const stopped = execute.call(
    {
      code: `console.log("before"); await tools.ls_docs(); await new Promise(() => {});`,
    },
    {
      query: () => Promise.reject(new Error("execute runs no SQL")),
      signal: controller.signal,
      call,
    },
  );
  await vi.waitFor(() => {
    expect(controller.signal.aborted).toBe(false);
  });
  await new Promise((done) => setTimeout(done, 50));
  controller.abort(new Error("cancelled"));
  const error: unknown = await stopped.catch((thrown: unknown) => thrown);
  expect(error).toBeInstanceOf(Error);
  expect(error instanceof Error && error.cause).toBe(controller.signal);
  expect(error instanceof Error && error.message).toBe("console.log: before\nCalled ls_docs once.");
});
