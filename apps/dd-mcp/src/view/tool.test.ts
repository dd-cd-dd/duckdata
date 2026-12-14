// The view's machinery, without a browser and without any real tool's run: what the agent reads
// of a call that goes wrong (implementTool's own argument check, a run that throws, a run its
// signal stopped), that a call's query results are released when it ends, and that every tool
// directory is found and listed with the server's own JSON Schema. Each tool tests its own run in
// its own directory (README.md, "For tool authors").

import { expect, test } from "vite-plus/test";
import { z } from "zod";
import { valueText } from "../data/protocol";
import { nodeBoot, nodeLake } from "../test/fixtures";
import Note from "../test/Note.svelte";
import { defineTool, inputSchemaOf, ToolDefinitionShape } from "../tool";
import { told } from "../answer";
import { implementTool, Stopped, type ToolContext, ViewTool } from "./tool";
import { next, NEXT } from "../answer";
import { appTools, tools } from "./tools";

const stop = new AbortController();
const context: ToolContext = {
  site: new URL("https://mcp.example/"),
  lake: nodeLake(nodeBoot({ lake: false })),
  signal: stop.signal,
  progress: () => undefined,
  host: undefined,
};
const definition = defineTool({
  name: "probe",
  title: "Probe",
  description: "A tool for this test.",
  input: z.strictObject({ pattern: z.string().min(1), count: z.int().min(0).default(0) }),
  annotations: { readOnlyHint: true },
});

test("a run's answer is its text", async () => {
  const tool = implementTool(definition, {
    run: ({ pattern }) => Promise.resolve({ text: `found ${pattern}`, shown: { note: "" } }),
    View: Note,
  });
  expect(await tool.call({ pattern: "x" }, context)).toMatchObject({
    kind: "answered",
    text: "found x",
  });
});

test("bad arguments and a run that throws are answered in text that says what failed", async () => {
  const tool = implementTool(definition, {
    run: () => Promise.reject(new Error("regex parse error: unclosed group")),
    View: Note,
  });
  const wrong = await tool.call({ pattern: 7, flags: "U" }, context);
  expect(wrong.kind).toBe("refused");
  expect(told("probe", wrong.kind, wrong.text)).toMatch(
    /^probe did not run; fix its arguments:\n.*"flags".*\bpattern\b/s,
  );
  const failed = await tool.call({ pattern: "(" }, context);
  expect(told("probe", failed.kind, failed.text)).toBe(
    "probe failed:\nregex parse error: unclosed group",
  );
});

test("a run its signal stopped is answered with the reason", async () => {
  const stopping = new AbortController();
  const tool = implementTool(definition, {
    run: (_, { lake, signal }) =>
      lake
        .query("select count(*) from range(100000000000)", { signal })
        .then(() => ({ text: "", shown: { note: "" } })),
    View: Note,
  });
  const call = tool.call({ pattern: "x" }, { ...context, signal: stopping.signal });
  setTimeout(() => {
    stopping.abort(new Stopped("the app tool's 40 s were up"));
  }, 200);
  const stopped = await call;
  expect(told("probe", stopped.kind, stopped.text)).toBe(
    "probe was stopped: the app tool's 40 s were up.",
  );
});

test("a result the run did not release is released when the call ends", async () => {
  const tool = implementTool(definition, {
    run: async (_, { lake }) => {
      const result = await lake.query("select i from range(10000000000) t(i)");
      return {
        text: valueText((await result.read(0, 1)).rows[0]?.[0] ?? null),
        shown: { note: "" },
      };
    },
    View: Note,
  });
  expect(await tool.call({ pattern: "x" }, context)).toMatchObject({
    kind: "answered",
    text: "0",
  });
  const started = performance.now();
  expect(await context.lake.rows("select 1 n", z.object({ n: z.number() }))).toEqual([{ n: 1 }]);
  expect(performance.now() - started).toBeLessThan(5000);
});

test("every tool directory's view.ts is found, and matches its tool.ts", () => {
  const definitions = import.meta.glob<{ name: string }>("../tools/*/tool.ts", {
    eager: true,
    import: "default",
  });
  expect(tools.every((tool) => tool instanceof ViewTool)).toBe(true);
  expect(tools.map((tool) => tool.definition.name)).toEqual(
    Object.values(definitions)
      .map((tool) => tool.name)
      .sort(),
  );
});

test("the view lists each tool with the server's own JSON Schema", () => {
  for (const [i, { definition: tool }] of tools.entries()) {
    expect(appTools[i]).toMatchObject({
      name: tool.name,
      description: tool.description,
      inputSchema: inputSchemaOf(tool.input),
    });
  }
});

test("a tool's input is strict, and its integers carry no bound zod made up", () => {
  expect(inputSchemaOf(definition.input)).toEqual({
    $schema: "https://json-schema.org/draft/2020-12/schema",
    type: "object",
    properties: {
      pattern: { type: "string", minLength: 1 },
      count: { type: "integer", minimum: 0, default: 0 },
    },
    required: ["pattern"],
    additionalProperties: false,
  });
  const loose = { ...definition, input: z.object({ pattern: z.string() }) };
  expect(ToolDefinitionShape.safeParse(loose).error?.issues[0]?.message).toMatch(/z\.strictObject/);
});

test("every next() in the tools' code names a tool, as a line NEXT matches", async () => {
  // What each pointer's arguments are is checked on real answers, in each tool's tests
  // (nextCalls in src/test/fixtures.ts); here, that no source names a tool that does not exist.
  const sources = import.meta.glob<string>("../**/*.ts", { query: "?raw", import: "default" });
  const names = tools.map((tool) => tool.definition.name);
  const pointed = new Set<string>();
  for (const [path, load] of Object.entries(sources)) {
    if (path.endsWith(".test.ts")) continue;
    for (const [, name] of (await load()).matchAll(/\bnext\(\s*"(\w+)"/g)) pointed.add(name ?? "");
  }
  expect(pointed.size).toBeGreaterThan(2);
  for (const name of pointed) expect(names).toContain(name);
  const line = next("run_sql", { sql: "from 'a.parquet' where \"x\" = '\n'" });
  expect([...`note\n${line}\nmore`.matchAll(NEXT)].map(([, tool, json]) => [tool, json])).toEqual([
    ["run_sql", JSON.stringify({ sql: "from 'a.parquet' where \"x\" = '\n'" })],
  ]);
});
