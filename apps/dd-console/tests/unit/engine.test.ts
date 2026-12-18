// Pins the duckdb-wasm behaviour that src/worker/engine.ts relies on, using the real engine. If an
// upgrade changes any of this, the worker's assumptions are wrong and this file says which.

import type { DuckDBConnection } from "@duckdb/duckdb-wasm/blocking";
import type { Int32, Utf8 } from "apache-arrow";
import { beforeAll, describe, expect, it } from "vite-plus/test";
import { duckdbErrorText } from "../../src/shared/protocol";
import { classifySql, SAMPLE_WITHOUT_SEED } from "../../src/shared/sql";
import { connect } from "./duckdb";

let conn: DuckDBConnection;

beforeAll(async () => {
  conn = await connect();
  conn.query<Record<string, never>>("LOAD json");
});

/**
 * What classifySql returns for `sql`. The lists are joined in SQL: the Node build loads its own
 * CommonJS copy of apache-arrow, so its vectors are not instances of this file's Vector.
 */
function classified(sql: string): {
  e: string;
  et: string;
  n: number;
  volatile: string[];
  outside: string[];
} {
  const table = conn.query<{ e: Utf8; et: Utf8; n: Int32; v: Utf8; o: Utf8 }>(
    `select e, et, n, array_to_string(volatile, ',') v, array_to_string(outside, ',') o from (${classifySql(sql)})`,
  );
  const value = (column: "e" | "et" | "n" | "v" | "o"): unknown => table.getChild(column)?.get(0);
  const list = (text: unknown): string[] =>
    typeof text === "string" && text !== "" ? text.split(",") : [];
  return {
    e: String(value("e")),
    et: String(value("et")),
    n: Number(value("n")),
    volatile: list(value("v")),
    outside: list(value("o")),
  };
}

function thrownBy(call: () => unknown): string {
  try {
    call();
  } catch (e) {
    return duckdbErrorText(e);
  }
  return "(nothing thrown)";
}

describe("classifySql", () => {
  it.each<[string, number, string[], string[]]>([
    ["select 'it''s'; select 2", 2, [], []],
    // A scalar that shares a table function's name is not taken for one; generators are cacheable.
    ["select upper('a') u, repeat('ab', 2) r", 1, [], []],
    // A sample with a seed draws the same rows every run; one without draws new rows.
    ["select * from range(10) t(i) using sample 10% (bernoulli, 42)", 1, [], []],
    ["select * from range(10) t(i) using sample 10%", 1, [SAMPLE_WITHOUT_SEED], []],
    ["select now(), random()", 1, ["now", "random"], []],
    // An SQL-standard value function has no parentheses, so the parser sees a column name.
    ["select current_date d", 1, ["current_date"], []],
    ["select 1 where exists (select 1 from read_parquet('y'))", 1, [], ["read_parquet"]],
  ])("classifies %s as a SELECT", (sql, n, volatile, outside) => {
    expect(classified(sql)).toEqual({ e: "false", et: "", n, volatile, outside });
  });

  it.each([
    ["selec 1", "parser"],
    ["select 1; selec 2", "parser"],
    ["create table t(x int)", "not implemented"],
    // Parses, so it runs its first statement; the second's Parser Error comes at run time.
    ["create temp table t as select 1; select * from query('selec 1')", "not implemented"],
  ])("classifies %s as not a SELECT, with error type %s", (sql, et) => {
    expect(classified(sql)).toMatchObject({ e: "true", et });
  });

  it("never runs what it classifies", () => {
    classified("create table never_created(x int)");
    expect(
      thrownBy(() => conn.query<Record<string, never>>("select * from never_created")),
    ).toMatch(/^Catalog Error: /);
  });
});
