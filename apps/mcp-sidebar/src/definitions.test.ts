// The sidebar's tool surface as Claude takes it (app-tools.md): a name and a first line it can
// list, a strict object schema, an object answer, 64 KiB in all; and the seven names the server's instructions and
// open-duckdata promise (infra/mcp-sidebar.ts), so the two cannot drift apart.

import { readFile } from "node:fs/promises";
import { expect, test } from "vite-plus/test";
import { z } from "zod";
import { DEFINITIONS, TOOLS } from "./definitions";

test("every tool is one Claude can list", () => {
  for (const { name, description, inputSchema, outputSchema } of TOOLS) {
    expect(name).toMatch(/^[a-z][a-z0-9_]{0,63}$/);
    expect(description.split("\n")[0]?.length).toBeLessThanOrEqual(200);
    expect(inputSchema["additionalProperties"]).toBe(false);
    // MCP's structuredContent is an object; each named type is printed once (declarations.ts).
    expect(outputSchema.type).toBe("object");
    expect(
      Object.keys(
        z.object({ $defs: z.record(z.string(), z.unknown()).default({}) }).parse(outputSchema)
          .$defs,
      ),
    ).not.toContainEqual(expect.stringMatching(/^__/));
  }
  expect(new TextEncoder().encode(JSON.stringify(TOOLS)).length).toBeLessThan(64 * 1024);
});

test("the server names the tools the sidebar offers", async () => {
  const server = await readFile(new URL("../../../infra/mcp-sidebar.ts", import.meta.url), "utf8");
  const promised = /const SIDEBAR_TOOLS =\s*"(.*)";/.exec(server)?.[1]?.split(/, | and /);
  expect(promised?.toSorted()).toEqual(TOOLS.map(({ name }) => name).toSorted());
});

test("a call's arguments are checked, and refused by name", () => {
  expect(DEFINITIONS.run_sql.input.safeParse({ sql: "select 1", limit: 5 }).success).toBe(false);
  expect(DEFINITIONS.show_tables.input.parse({})).toEqual({ schemas: ["data"] });
  expect(DEFINITIONS.show_columns.input.safeParse({ tables: ["data.bls ces"] }).success).toBe(
    false,
  );
  // Code keeps its leading lines, so a line an error names is the line written.
  expect(DEFINITIONS.execute.input.safeParse({ code: " \n\t" }).success).toBe(false);
  expect(DEFINITIONS.execute.input.parse({ code: "\nreturn 1" })).toEqual({ code: "\nreturn 1" });
});
