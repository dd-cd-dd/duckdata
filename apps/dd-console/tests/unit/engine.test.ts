// Pins the duckdb-wasm behaviour that src/worker/engine.ts relies on, using the real engine. If an
// upgrade changes any of this, the worker's assumptions are wrong and this file says which.

import { readFileSync } from "node:fs";
import type { DuckDBConnection } from "@duckdb/duckdb-wasm/blocking";
import type { Int32, Utf8 } from "apache-arrow";
import { beforeAll, describe, expect, it } from "vite-plus/test";
import { duckdbErrorText } from "../../src/shared/protocol";
import { classifySql, SAMPLE_WITHOUT_SEED } from "../../src/shared/sql";
import { rowsFromStream } from "../../src/store";
import { connect, DIST, storedBytes } from "./duckdb";

let conn: DuckDBConnection;

beforeAll(async () => {
  conn = await connect();
  conn.query<Record<string, never>>("LOAD json");
  conn.query<Record<string, never>>("create sequence s");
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
    ["select * from repeat(1, 3), generate_series(2), unnest([1]), range(1)", 1, [], []],
    // A qualified column named like a clock function is just a column.
    ["select x.current_date from (select 1 current_date) x", 1, [], []],
    // A sample with a seed draws the same rows every run; one without draws new rows.
    ["select * from range(10) t(i) using sample 10% (bernoulli, 42)", 1, [], []],
    ["select * from range(10) t(i) using sample 10%", 1, [SAMPLE_WITHOUT_SEED], []],
    ["select * from range(10) tablesample 5%", 1, [SAMPLE_WITHOUT_SEED], []],
    ["select now(), random()", 1, ["now", "random"], []],
    ["select nextval('s')", 1, ["nextval"], []],
    // ICU's today() is not in duckdb_functions() until ICU loads.
    ["select today()", 1, ["today"], []],
    // An SQL-standard value function has no parentheses, so the parser sees a column name.
    ["select current_date d", 1, ["current_date"], []],
    // Listed as CONSISTENT by duckdb_functions(), but it reads the clock.
    ["select current_localtimestamp() t", 1, ["current_localtimestamp"], []],
    ["select * from read_csv('x.csv')", 1, [], ["read_csv"]],
    ["select 1 where exists (select 1 from read_parquet('y'))", 1, [], ["read_parquet"]],
    // An extension's table function counts even before the extension is loaded.
    ["select * from read_xlsx('x.xlsx')", 1, [], ["read_xlsx"]],
    ["/* a */ -- b", 0, [], []],
  ])("classifies %s as a SELECT", (sql, n, volatile, outside) => {
    expect(classified(sql)).toEqual({ e: "false", et: "", n, volatile, outside });
  });

  it.each([
    ["selec 1", "parser"],
    ["select 1; selec 2", "parser"],
    ["create table t(x int)", "not implemented"],
    ["set threads=1", "not implemented"],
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

describe("pending queries", () => {
  it("report parser errors as JSON, which duckdbErrorText turns into DuckDB's text form", () => {
    const raw = conn.useUnsafe((b, c) => {
      try {
        b.startPendingQuery(c, "selec 1", true);
      } catch (e) {
        return e instanceof Error ? e.message : String(e);
      }
      return "(nothing thrown)";
    });
    expect(raw).toMatch(/^\{"exception_type":"Parser"/);
    expect(duckdbErrorText(new Error(raw))).toBe(
      thrownBy(() => conn.query<Record<string, never>>("selec 1")),
    );
    expect(duckdbErrorText(new Error(raw))).toBe(
      'Parser Error: syntax error at or near "selec"\n\nLINE 1: selec 1\n        ^^^^^',
    );
  });

  it("throw exactly 'query was canceled' after cancelPendingQuery, and the connection survives", () => {
    const message = conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select count(*) from range(3000000000)", true);
      b.cancelPendingQuery(c);
      try {
        while (header === null) {
          header = b.pollPendingQuery(c);
        }
      } catch (e) {
        return duckdbErrorText(e);
      }
      return "(finished)";
    });
    expect(message).toBe("query was canceled");
    expect(conn.query<{ x: Int32 }>("select 42 x").getChild("x")?.get(0)).toBe(42);
  });

  it("return only the last statement's result for multi-statement text", () => {
    const table = conn.query<{ b: Int32 }>("select 1 a; select 2 b");
    expect([table.schema.fields.map((f) => f.name), table.getChild("b")?.get(0)]).toEqual([
      ["b"],
      2,
    ]);
  });

  it("leave an abandoned stream blocking the connection until a new pending query is drained", () => {
    conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select * from range(250000)", true);
      while (header === null) {
        header = b.pollPendingQuery(c);
      }
      b.fetchQueryResults(c);
    });
    expect(thrownBy(() => conn.query<{ x: Int32 }>("select 1 x"))).toMatch(/Resource In Use/);
    // The worker's drain: a new pending query, polled and fetched to its zero-length end.
    conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select 1", false);
      while (header === null) {
        header = b.pollPendingQuery(c);
      }
      for (let chunk = b.fetchQueryResults(c); chunk === null || chunk.length > 0;) {
        chunk = b.fetchQueryResults(c);
      }
    });
    expect(conn.query<{ x: Int32 }>("select 1 x").getChild("x")?.get(0)).toBe(1);
  });
});

it("the browser blocking build still URI-encodes header values (duckdb-wasm#2306), which the If-Match fix in engine.ts undoes", () => {
  // When this fails the runtime stopped encoding header values: the fix still passes values
  // through unchanged, but it can then be removed.
  const runtime = readFileSync(new URL("duckdb-browser-blocking.mjs", DIST), "utf8");
  expect(runtime).toMatch(/\.setRequestHeader\(\w+,encodeURI\(UTF8ToString\(\w+\)\)\)/);
});

it("rowsFromStream reads a page of a stored result and stops reading right after it", async () => {
  const stored = storedBytes(conn, "select range x from range(250000)");
  const page = async (first: number): Promise<{ values: number[]; pulled: number }> => {
    // The stored file in 64 KiB pieces, counting what the reader pulled.
    let at = 0;
    const stream = new ReadableStream<Uint8Array>(
      {
        pull(controller) {
          if (at >= stored.length) {
            controller.close();
            return;
          }
          const piece = stored.slice(at, at + 65_536);
          at += piece.length;
          controller.enqueue(piece);
        },
      },
      { highWaterMark: 0 },
    );
    const { table, skip } = await rowsFromStream(stream, first, 1000);
    const column = table.getChild("x");
    const shown = Math.max(0, Math.min(1000, table.numRows - skip));
    return {
      values: Array.from({ length: shown }, (_, i) => Number(column?.get(skip + i))),
      pulled: at,
    };
  };
  const span = (from: number, length: number): number[] =>
    Array.from({ length }, (_, i) => from + i);
  const first = await page(0);
  expect(first.values).toEqual(span(0, 1000));
  expect(first.pulled).toBeLessThan(stored.length / 20);
  // The last page is short, and one past the end is empty.
  expect((await page(249_500)).values).toEqual(span(249_500, 500));
  expect((await page(250_000)).values).toEqual([]);
  const empty = await rowsFromStream(
    new Blob([storedBytes(conn, "select 1 x where false")]).stream(),
    0,
    1000,
  );
  expect([empty.table.numRows, empty.skip, empty.table.schema.fields.map((f) => f.name)]).toEqual([
    0,
    0,
    ["x"],
  ]);
});
