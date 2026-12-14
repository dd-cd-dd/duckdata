// The fixtures tools test with: the site served from this process, and a Lake with the published
// lake attached, reading it as the view reads it.

import { describe, expect, test } from "vite-plus/test";
import { z } from "zod";
import { loadKb } from "../kb/kb";
import { toolContext } from "./fixtures";

const context = await toolContext();

describe("the served site", () => {
  test("serves the knowledge base and DuckDB's files as a build does", async () => {
    const kb = await loadKb(context.site);
    expect(kb.files.length).toBeGreaterThan(50);
    const readme = await fetch(new URL("kb/docs/README.md", context.site));
    expect([readme.status, readme.headers.get("content-type")]).toEqual([
      200,
      "text/markdown; charset=utf-8",
    ]);
    const mcp = await fetch(new URL("mcp", context.site), {
      method: "POST",
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "ping" }),
    });
    expect(await mcp.json()).toMatchObject({ id: 1, result: {} });
  });
});

describe("the lake", () => {
  test("is attached as `lake`, with the catalog's counts and comments", async () => {
    const Table = z.object({ rows: z.bigint(), comment: z.string().nullable() });
    const [table] = await context.lake.rows(
      `select estimated_size::bigint "rows", comment from duckdb_tables()
       where database_name = 'lake' and schema_name = 'ces' and table_name = 'annual'
       and comment is not null`,
      Table,
    );
    expect(table?.rows).toBeGreaterThan(30_000n);
    const [counted] = await context.lake.rows(
      "select count(*) n from lake.data.bls.ces.annual",
      z.object({ n: z.bigint() }),
    );
    expect(counted?.n).toBe(table?.rows);
  });
});
