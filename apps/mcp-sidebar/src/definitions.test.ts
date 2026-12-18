// The sidebar's tool surface: the seven names the server's instructions and open-duckdata promise
// (infra/mcp-sidebar.ts), so the two cannot drift apart, and each call's arguments checked.

import { readFile } from "node:fs/promises";
import { expect, test } from "vite-plus/test";
import { DEFINITIONS, TOOLS } from "./definitions";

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
