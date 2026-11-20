// Pins the duckdb-wasm behaviour that src/worker/engine.ts relies on, using the real engine (the
// Node blocking build of the same pinned package). If an upgrade changes any of this, the worker's
// assumptions are wrong and this file says which.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { type Int32, MessageReader, tableFromIPC, type TypeMap, type Utf8 } from "apache-arrow";
import {
  createDuckDB,
  type DuckDBBindings,
  type DuckDBConnection,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { beforeAll, describe, expect, it } from "vitest";
import { duckdbErrorPrefix, duckdbErrorText, MEMORY_LIMIT_GB } from "../../src/shared/protocol";
import { classifySql, MEMORY_SQL, SAMPLE_WITHOUT_SEED } from "../../src/shared/sql";
import { rowsFromStream } from "../../src/store";

const DIST = new URL("../../node_modules/@duckdb/duckdb-wasm/dist/", import.meta.url);

let conn: DuckDBConnection;

beforeAll(async () => {
  const db = await createDuckDB(
    {
      base: {
        mainModule: fileURLToPath(new URL("duckdb-base.wasm", DIST)),
        mainWorker: "",
      },
    },
    new VoidLogger(),
    NODE_RUNTIME,
  );
  await db.instantiate(() => undefined);
  db.open({});
  conn = db.connect();
  conn.query<Record<string, never>>("LOAD json");
  conn.query<Record<string, never>>("create sequence s");
});

/**
 * What classifySql returns for `sql`: $.error as text, its type, the statement count, and the
 * functions that make a SELECT uncacheable. The lists are joined in SQL: the Node build loads its
 * own CommonJS copy of apache-arrow, so its vectors are not instances of this file's Vector (in
 * the browser bundle there is one copy).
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

/** Run `sql` as the worker does and return every chunk: header, batches, but not the end. */
function streamed(b: DuckDBBindings, c: number, sql: string): Uint8Array[] {
  let header = b.startPendingQuery(c, sql, true);
  while (header === null) {
    header = b.pollPendingQuery(c);
  }
  const chunks = [header];
  for (;;) {
    const chunk = b.fetchQueryResults(c);
    if (chunk !== null && chunk.length === 0) {
      return chunks;
    }
    if (chunk !== null) {
      chunks.push(chunk);
    }
  }
}

/** The worker's row count: skip each message body explicitly, sum record batch lengths. */
function chunkRows(chunk: Uint8Array): number {
  const reader = new MessageReader(chunk);
  let rows = 0;
  for (let message = reader.readMessage(); message !== null; message = reader.readMessage()) {
    reader.readMessageBody(message.bodyLength);
    if (message.isRecordBatch()) {
      rows += message.header().length;
    }
  }
  return rows;
}

const EOS = new Uint8Array([0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0]);

function concat(parts: readonly Uint8Array[]): Uint8Array {
  const all = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const part of parts) {
    all.set(part, at);
    at += part.length;
  }
  return all;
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
  const select = (n: number, volatile: string[] = [], outside: string[] = []) => ({
    e: "false",
    et: "",
    n,
    volatile,
    outside,
  });

  it.each([
    ["select 1", 1],
    ["select * from range(10)", 1],
    ["select 1; select 2", 2],
    // A scalar that shares a table function's name is not taken for one.
    ["select upper('a') u, repeat('ab', 2) r", 1],
    ["select * from repeat(1, 3), generate_series(2), unnest([1])", 1],
    // A column that happens to be named like a clock function, qualified, is just a column.
    ["select x.current_date from (select 1 current_date) x", 1],
    // A sample with a seed draws the same rows every run.
    ["select * from range(10) t(i) using sample 10% (bernoulli, 42)", 1],
  ])("accepts %s as a cacheable SELECT", (sql, n) => {
    expect(classified(sql)).toEqual(select(n));
  });

  it.each([
    ["select now()", "now"],
    ["select random()", "random"],
    ["select uuid()", "uuid"],
    ["select setseed(0.5)", "setseed"],
    ["select nextval('s')", "nextval"],
    ["select today()", "today"],
    ["select get_current_time()", "get_current_time"],
    // SQL-standard value functions: no parentheses, so the parser sees column names.
    ["select current_date d", "current_date"],
    ["select current_timestamp t", "current_timestamp"],
    ["select current_time t", "current_time"],
    ["select localtimestamp t", "localtimestamp"],
    ["select localtime t", "localtime"],
    // Listed as CONSISTENT by duckdb_functions(), but they read the clock.
    ["select current_localtimestamp() t", "current_localtimestamp"],
    ["select current_localtime() t", "current_localtime"],
    // A sample with no REPEATABLE seed draws new rows on every run.
    ["select * from range(10) t(i) using sample 10%", SAMPLE_WITHOUT_SEED],
    ["select * from range(10) tablesample 5%", SAMPLE_WITHOUT_SEED],
    ["select * from (select 1) using sample reservoir(1000 rows)", SAMPLE_WITHOUT_SEED],
  ])("marks %s volatile because of %s", (sql, name) => {
    expect(classified(sql)).toEqual(select(1, [name]));
  });

  it.each([
    ["select * from read_csv('x.csv')", "read_csv"],
    ["select * from glob('*')", "glob"],
    ["select 1 where exists (select 1 from read_parquet('y'))", "read_parquet"],
    // An extension's table function counts even before the extension is loaded.
    ["select * from read_xlsx('x.xlsx')", "read_xlsx"],
  ])("marks %s as reading outside the lake because of %s", (sql, name) => {
    expect(classified(sql)).toEqual(select(1, [], [name]));
  });

  it.each(["-- just a comment", "/* a */ -- b", "  ;  "])("counts no statements in %j", (sql) => {
    expect(classified(sql)).toEqual(select(0));
  });

  it.each(["create table t(x int)", "set threads=1", "insert into t values (1)", "selec 1"])(
    "marks %s as not a SELECT",
    (sql) => {
      expect(classified(sql).e).not.toBe("false");
    },
  );

  it.each([
    ["selec 1", "parser"],
    ["select 1; selec 2", "parser"],
    ["create table t(x int)", "not implemented"],
    // Parses, so it runs its first statement; the second's Parser Error comes at run time.
    ["create temp table t as select 1; select * from query('selec 1')", "not implemented"],
  ])("gives %s the error type %s", (sql, et) => {
    expect(classified(sql).et).toBe(et);
  });

  it("never runs what it classifies", () => {
    classified("create table never_created(x int)");
    expect(
      thrownBy(() => conn.query<Record<string, never>>("select * from never_created")),
    ).toMatch(/^Catalog Error: /);
  });
});

describe("pending queries", () => {
  it("throw synchronously on catalog errors", () => {
    const message = conn.useUnsafe((b, c) =>
      thrownBy(() => b.startPendingQuery(c, "select * from nope", true)),
    );
    expect(duckdbErrorPrefix(message)).toEqual({ kind: "prefix", prefix: "Catalog Error" });
  });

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
    const text = duckdbErrorText(new Error(raw));
    expect(text).toBe(
      'Parser Error: syntax error at or near "selec"\n\nLINE 1: selec 1\n        ^^^^^',
    );
    expect(text).toBe(thrownBy(() => conn.query<Record<string, never>>("selec 1")));
    expect(duckdbErrorPrefix(text)).toEqual({ kind: "prefix", prefix: "Parser Error" });
  });

  it("throw exactly 'query was canceled' after cancelPendingQuery, and the connection survives", () => {
    const message = conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select count(*) from range(3000000000)", true);
      expect(header).toBeNull();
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
    expect(table.schema.fields.map((f) => f.name)).toEqual(["b"]);
    expect(table.getChild("b")?.get(0)).toBe(2);
  });
});

describe("result streams", () => {
  it.each([
    ["select 7 x", 1],
    ["select * from range(5000) r", 5000],
  ])("%s: header + chunks + EOS decodes, and the chunk row count matches", (sql, rows) => {
    const chunks = conn.useUnsafe((b, c) => streamed(b, c, sql));
    const table = tableFromIPC<TypeMap>(concat([...chunks, EOS]));
    expect(table.numRows).toBe(rows);
    expect(chunks.slice(1).reduce((n, chunk) => n + chunkRows(chunk), 0)).toBe(rows);
  });

  it("streams every row of range(250000): there is no cap", () => {
    const chunks = conn.useUnsafe((b, c) => streamed(b, c, "select * from range(250000) r"));
    expect(chunks.slice(1).reduce((n, chunk) => n + chunkRows(chunk), 0)).toBe(250_000);
    expect(tableFromIPC<TypeMap>(concat([...chunks, EOS])).numRows).toBe(250_000);
  });

  it(`accepts the worker's memory settings: ${String(MEMORY_LIMIT_GB)} GB and no spilling`, () => {
    for (const setting of MEMORY_SQL) {
      conn.query<Record<string, never>>(setting);
    }
    const limit = conn.query<{ m: Utf8; t: Utf8 }>(
      "select current_setting('memory_limit') m, current_setting('max_temp_directory_size') t",
    );
    // DuckDB prints 2 GB (10^9) in GiB.
    expect(limit.getChild("m")?.get(0)).toBe("1.8 GiB");
    expect(limit.getChild("t")?.get(0)).toBe("0 bytes");
  });

  it("an abandoned stream blocks the connection until a new pending query is drained", () => {
    conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select * from range(250000)", true);
      while (header === null) {
        header = b.pollPendingQuery(c);
      }
      expect(b.fetchQueryResults(c)?.length).toBeGreaterThan(0);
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
    expect(classified("select 1")).toEqual({ e: "false", et: "", n: 1, volatile: [], outside: [] });
  });
});

describe("the browser blocking build's HTTP runtime", () => {
  it("still URI-encodes header values (duckdb-wasm#2306), which the If-Match fix in engine.ts undoes", () => {
    // When this fails the runtime stopped encoding header values: the fix still passes values
    // through unchanged, but it can then be removed.
    const runtime = readFileSync(new URL("duckdb-browser-blocking.mjs", DIST), "utf8");
    expect(runtime).toMatch(/\.setRequestHeader\(\w+,encodeURI\(UTF8ToString\(\w+\)\)\)/);
  });
});

describe("a page of a stored result (src/store.ts rowsFromStream)", () => {
  const ROWS = 250_000;
  let stored: Uint8Array;

  beforeAll(() => {
    const chunks = conn.useUnsafe((b, c) =>
      streamed(b, c, `select range x from range(${String(ROWS)})`),
    );
    stored = concat([...chunks, EOS]);
  });

  /** The stored file as a stream of 64 KiB pieces, counting what the reader pulled. */
  function counted(bytes: Uint8Array): {
    stream: ReadableStream<Uint8Array>;
    pulled: () => number;
  } {
    let at = 0;
    const stream = new ReadableStream<Uint8Array>(
      {
        pull(controller) {
          if (at >= bytes.length) {
            controller.close();
            return;
          }
          const piece = bytes.slice(at, at + 65_536);
          at += piece.length;
          controller.enqueue(piece);
        },
      },
      { highWaterMark: 0 },
    );
    return { stream, pulled: () => at };
  }

  /** The values of column x in a page, as numbers. */
  async function page(first: number, count: number): Promise<{ values: number[]; pulled: number }> {
    const source = counted(stored);
    const { table, skip } = await rowsFromStream(source.stream, first, count);
    expect(table.schema.fields.map((f) => f.name)).toEqual(["x"]);
    // Whole batches, never sliced: the page is rows [skip, skip + count) of the table.
    const column = table.getChild("x");
    const shown = Math.max(0, Math.min(count, table.numRows - skip));
    const values = Array.from({ length: shown }, (_, i) => Number(column?.get(skip + i)));
    return { values, pulled: source.pulled() };
  }

  const span = (from: number, length: number): number[] =>
    Array.from({ length }, (_, i) => from + i);

  it("reads the first page and stops reading right after it", async () => {
    const { values, pulled } = await page(0, 1000);
    expect(values).toEqual(span(0, 1000));
    expect(pulled).toBeLessThan(stored.length / 20);
  });

  it("takes a page that straddles two record batches", async () => {
    // DuckDB sends 2,048-row batches, so rows 2,000–2,999 come from the first two.
    expect((await page(2000, 1000)).values).toEqual(span(2000, 1000));
  });

  it("skips to the last page, which may be short", async () => {
    const last = await page(249_000, 1000);
    expect(last.values).toEqual(span(249_000, 1000));
    expect((await page(249_500, 1000)).values).toEqual(span(249_500, 500));
  });

  it("gives an empty table with the schema for no rows", async () => {
    const chunks = conn.useUnsafe((b, c) => streamed(b, c, "select range x from range(0)"));
    const { table, skip } = await rowsFromStream(counted(concat([...chunks, EOS])).stream, 0, 1000);
    expect([table.numRows, skip]).toEqual([0, 0]);
    expect(table.schema.fields.map((f) => f.name)).toEqual(["x"]);
  });
});
