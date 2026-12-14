// The data layer's DuckDB work, on the real engine: the Node build of the same duckdb-wasm package
// the worker runs, through the same bindings interface. What needs a browser (OPFS, the worker,
// the lake over HTTP) is checked in one (README.md, "Testing the data layer"); the worker's request
// handling and the page's client are tested in serve.test.ts.

import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  createDuckDB,
  type DuckDBBindings,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { beforeAll, describe, expect, test } from "vite-plus/test";
import { copySql, duck, execute, Failed, failure, Kept, memoryStore } from "./engine";
import { FromWorker, Replies, ToWorker, valueText, type Row } from "./protocol";

let db: DuckDBBindings;
let conn: number;

beforeAll(async () => {
  const wasm = new URL(
    "../../node_modules/@duckdb/duckdb-wasm/dist/duckdb-base.wasm",
    import.meta.url,
  );
  db = await createDuckDB(
    { base: { mainModule: fileURLToPath(wasm), mainWorker: "" } },
    new VoidLogger(),
    NODE_RUNTIME,
  );
  await db.instantiate(() => undefined);
  db.open({});
  conn = db.connect().useUnsafe((_, id) => id);
  db.runQuery(conn, "SET TimeZone = 'UTC'");
  db.runQuery(conn, "create type mood as enum ('calm', 'busy')");
});

/** Run `sql` the way the worker does and keep its result. */
async function kept(sql: string, cancelled = (): boolean => false): Promise<Kept> {
  const result = new Kept(memoryStore());
  await execute(db, conn, sql, result.sink, cancelled);
  result.end("done");
  return result;
}

/** The message a promise rejects with, as the worker would report it. */
const failed = (promise: Promise<unknown>): Promise<ReturnType<typeof failure>> =>
  promise.then(
    () => ({ kind: "sql", message: "(it did not fail)" }),
    (error: unknown) => failure(error),
  );

describe("values", () => {
  test("every DuckDB type arrives exact, with its type named as DuckDB names it", async () => {
    const result = await kept(`select
      1::tinyint ti, 200::utinyint uti, -3::bigint bi, 18446744073709551615::ubigint ub,
      170141183460469231731687303715884105727::hugeint hi, -123.45::decimal(10,2) d,
      -12345678901234567890.123456::decimal(38,6) d38, 0.5::decimal(3,3) frac, 42::decimal(4,0) whole,
      1.5::float f, 'nan'::double dn, '-inf'::double di,
      date '2024-02-29' dt, date '1969-12-31' before, 'infinity'::date dinf,
      timestamp '2024-01-02 03:04:05.123456' ts, timestamptz '2024-01-02 03:04:05.5+02' tz,
      timestamp_ns '1969-12-31 23:59:59.123456789' tns, timestamp_s '2024-01-02 03:04:05' tss,
      time '12:34:56.789' t, interval '1 year 2 months 3 days 04:05:06.7' iv, interval '-1 day' neg,
      interval 0 seconds zero, 'a\\x00b'::blob bl, 'it''s' s, [1, null, 3] l, [[1], []] ll,
      {'a': 1, 'b': [true]} st, map {'k': 1, 'j': 2} m, [1, 2, 3]::int[3] arr, 'busy'::mood e,
      union_value(str := 'x')::union(num int, str varchar) un, null::int n, true b`);
    expect(
      Object.fromEntries(
        result.columns.map((column, i) => [column.name, [column.type, result.read(0, 1)[0]?.[i]]]),
      ),
    ).toEqual({
      ti: ["TINYINT", 1],
      uti: ["UTINYINT", 200],
      bi: ["BIGINT", -3n],
      ub: ["UBIGINT", 18446744073709551615n],
      hi: ["HUGEINT", 170141183460469231731687303715884105727n],
      d: ["DECIMAL(10,2)", "-123.45"],
      d38: ["DECIMAL(38,6)", "-12345678901234567890.123456"],
      frac: ["DECIMAL(3,3)", "0.500"],
      whole: ["DECIMAL(4,0)", 42n],
      f: ["FLOAT", 1.5],
      dn: ["DOUBLE", Number.NaN],
      di: ["DOUBLE", Number.NEGATIVE_INFINITY],
      dt: ["DATE", "2024-02-29"],
      before: ["DATE", "1969-12-31"],
      dinf: ["DATE", "infinity"],
      ts: ["TIMESTAMP", "2024-01-02T03:04:05.123456Z"],
      tz: ["TIMESTAMP WITH TIME ZONE", "2024-01-02T01:04:05.5Z"],
      tns: ["TIMESTAMP_NS", "1969-12-31T23:59:59.123456789Z"],
      tss: ["TIMESTAMP_S", "2024-01-02T03:04:05Z"],
      t: ["TIME", "12:34:56.789"],
      iv: ["INTERVAL", "1 year 2 months 3 days 04:05:06.7"],
      neg: ["INTERVAL", "-1 day"],
      zero: ["INTERVAL", "00:00:00"],
      bl: ["BLOB", new Uint8Array([97, 0, 98])],
      s: ["VARCHAR", "it's"],
      l: ["INTEGER[]", [1, null, 3]],
      ll: ["INTEGER[][]", [[1], []]],
      st: ["STRUCT(a INTEGER, b BOOLEAN[])", { a: 1, b: [true] }],
      m: [
        "MAP(VARCHAR, INTEGER)",
        [
          ["k", 1],
          ["j", 2],
        ],
      ],
      arr: ["INTEGER[3]", [1, 2, 3]],
      e: ["VARCHAR", "busy"],
      un: ["UNION(num INTEGER, str VARCHAR)", "x"],
      n: ["INTEGER", null],
      b: ["BOOLEAN", true],
    });
  });

  test("a timestamp's text is one DuckDB reads back as the same timestamp", async () => {
    const [row] = (await kept("select timestamp '2024-01-02 03:04:05.25' t")).read(0, 1);
    const text = typeof row?.[0] === "string" ? row[0] : "";
    expect(text).toBe("2024-01-02T03:04:05.25Z");
    const [same] = (
      await kept(`select timestamp '2024-01-02 03:04:05.25' = '${text}'::timestamp`)
    ).read(0, 1);
    expect(same).toEqual([true]);
    expect(new Date(text).toISOString()).toBe("2024-01-02T03:04:05.250Z");
  });

  test("dates and timestamps past what a JS Date holds, and infinite ones, are exact", async () => {
    const result = await kept(`select
      date '5881580-07-10' dmax, timestamp '294247-01-10 04:00:54.775806' tmax,
      'infinity'::timestamp ti, '-infinity'::timestamp tni, 'infinity'::timestamptz tzi,
      '-infinity'::date dni, date '0001-01-01' first, '0001-01-01 (BC)'::date bc`);
    expect(result.read(0, 1)).toEqual([
      [
        "+5881580-07-10",
        "+294247-01-10T04:00:54.775806Z",
        "infinity",
        "-infinity",
        "infinity",
        "-infinity",
        "0001-01-01",
        "0000-01-01",
      ],
    ]);
    // Every 997th day from year 1 to 9999 reads as DuckDB itself writes it.
    const days = await kept(
      "select d, d::varchar from (select date '0001-01-01' + (i * 997)::int d from range(3660) t(i))",
    );
    const rows = days.read(0, days.rows);
    expect(rows.length).toBe(3660);
    expect(rows.filter(([ours, duckdb]) => ours !== duckdb)).toEqual([]);
  });

  test("nulls inside lists, structs and maps stay null", async () => {
    const result = await kept(
      "select [null]::int[] l, {'a': null}::struct(a int) s, null::struct(a int) whole, map {'k': null}::map(varchar, int) m",
    );
    expect(result.read(0, 1)).toEqual([[[null], { a: null }, null, [["k", null]]]]);
  });

  test("bytes are copied out of Arrow's buffer, so structured clone carries only them", async () => {
    const [row] = (await kept("select 'abc'::blob b from range(3000)")).read(2500, 1);
    const bytes = row?.[0];
    expect(bytes instanceof Uint8Array ? bytes.buffer.byteLength : -1).toBe(3);
  });

  test("valueText reads as DuckDB writes values", () => {
    const row: Row = [
      null,
      "it's",
      7n,
      Number.NaN,
      Number.POSITIVE_INFINITY,
      new Uint8Array([97, 0, 92]),
      [1, "x", null],
      { a: [true] },
    ];
    expect(row.map((value) => valueText(value))).toEqual([
      "NULL",
      "it's",
      "7",
      "nan",
      "inf",
      "a\\x00\\x5C",
      "[1, x, NULL]",
      "{'a': [true]}",
    ]);
  });
});

describe("kept results", () => {
  test("pages cross DuckDB's 2,048-row chunks and stop at the end, never cut short", async () => {
    const result = await kept("select i, 'r' || i::varchar label from range(5000) t(i)");
    expect(result.rows).toBe(5000);
    expect(result.columns).toEqual([
      { name: "i", type: "BIGINT" },
      { name: "label", type: "VARCHAR" },
    ]);
    const ids = (offset: number, limit: number): unknown[] =>
      result.read(offset, limit).map((row) => row[0]);
    expect(ids(0, 3)).toEqual([0n, 1n, 2n]);
    expect(ids(2046, 4)).toEqual([2046n, 2047n, 2048n, 2049n]);
    expect(ids(4998, 10)).toEqual([4998n, 4999n]);
    expect(ids(5000, 10)).toEqual([]);
    const all = ids(0, 5000);
    expect(all.length).toBe(5000);
    expect(all[4999]).toBe(4999n);
  });

  test("a page waits for rows not stored yet, and the end of the query; a closed result fails it", async () => {
    const result = new Kept(memoryStore());
    const run = execute(db, conn, "select i from range(100000) t(i)", result.sink, () => false);
    const early = await result.page(0, 3);
    expect(early.rows).toEqual([[0n], [1n], [2n]]);
    const whole = result.page(0, Number.MAX_SAFE_INTEGER);
    await run;
    result.end("done");
    expect(await whole).toMatchObject({ stored: 100_000, done: true });
    expect((await whole).rows.length).toBe(100_000);

    const dropped = new Kept(memoryStore());
    const waiting = dropped.page(0, 1);
    dropped.close();
    expect(await failed(waiting)).toEqual({ kind: "cancelled", message: "the query was dropped" });
  });

  test("a statement with no rows keeps its columns; the last of several statements is the result", async () => {
    const empty = await kept("select 1 a where false");
    expect([empty.rows, empty.columns, empty.read(0, 10)]).toEqual([
      0,
      [{ name: "a", type: "INTEGER" }],
      [],
    ]);
    const last = await kept("create temp table t as select 1 x; select x + 1 y from t");
    expect([last.columns[0]?.name, last.read(0, 1)]).toEqual(["y", [[2]]]);
  });
});

describe("failures", () => {
  test("DuckDB's own message comes back verbatim, and the connection runs the next query", async () => {
    const binder = await failed(kept("select nope from range(1)"));
    expect(binder.kind).toBe("sql");
    expect(binder.message).toMatch(/^Binder Error: Referenced column "nope" not found/);
    // A parser error, which startPendingQuery reports as JSON, reads as every other error does.
    const parser = await failed(kept("selec 1"));
    expect(parser.kind).toBe("sql");
    expect(parser.message).toMatch(
      /^Parser Error: syntax error at or near "selec"\n\nLINE 1: selec 1/,
    );
    expect((await kept("select 1")).read(0, 1)).toEqual([[1]]);
  });

  test("a cancelled query stops while DuckDB runs it, and the next query runs", async () => {
    let polls = 0;
    const said = await failed(kept("select count(*) from range(10000000000)", () => ++polls > 2));
    expect(said).toEqual({ kind: "cancelled", message: "cancelled while DuckDB ran it" });
    expect((await kept("select 2")).read(0, 1)).toEqual([[2]]);
  });

  test("a query cancelled while its rows stream is stopped, and the connection is cleared for the next", async () => {
    const result = new Kept(memoryStore());
    const said = await failed(
      execute(db, conn, "select * from range(100000000)", result.sink, () => result.rows > 0),
    );
    expect(said.kind).toBe("cancelled");
    expect(result.rows).toBeLessThan(100_000_000);
    expect((await kept("select 3")).read(0, 1)).toEqual([[3]]);
  });

  test("failure() tells DuckDB's failures from the browser's and the layer's own", () => {
    expect(failure(new Failed("missing", "no result 4"))).toEqual({
      kind: "missing",
      message: "no result 4",
    });
    expect(failure(new WebAssembly.RuntimeError("unreachable")).kind).toBe("engine");
    expect(failure(new DOMException("aborted", "AbortError")).kind).toBe("cancelled");
    // Not DuckDB's: a fault of the layer, which the SQL cannot fix.
    expect(failure(new TypeError("x is undefined"))).toEqual({
      kind: "internal",
      message: "the data layer failed: x is undefined",
    });
    const thrown = (error: Error): unknown => {
      try {
        return duck(() => {
          throw error;
        });
      } catch (caught) {
        return failure(caught);
      }
    };
    // How DuckDB reports a File snapshot the browser will no longer read.
    expect(
      thrown(new Error("IO Error: NotReadableError: The requested file could not be read")),
    ).toMatchObject({ kind: "storage" });
    expect(thrown(new Error("Binder Error: no"))).toEqual({
      kind: "sql",
      message: "Binder Error: no",
    });
  });

  test("DuckDB's advice to install an extension says what this view has instead", async () => {
    const said = await failed(kept("select st_point(1, 2)"));
    expect(said.kind).toBe("sql");
    expect(said.message).toMatch(/INSTALL spatial;/);
    expect(said.message).toMatch(
      /\nThis DuckDB runs in a browser view that has only the extensions httpfs, ducklake, parquet, json, icu and can reach only its own site/,
    );
  });
});

describe("save", () => {
  test("copySql writes one query to a file, whatever ends it, and says how many rows", async () => {
    const dir = mkdtempSync(join(tmpdir(), "dd-mcp-"));
    const path = join(dir, "out.csv");
    const counted = await kept(
      copySql(db, "select i, 'a;--' s from range(3) t(i); -- the end\n;", path),
    );
    expect(counted.read(0, 1)).toEqual([[3n]]);
    expect(readFileSync(path, "utf8")).toBe("i,s\n0,a;--\n1,a;--\n2,a;--\n");
    expect(copySql(db, "from t", "a.parquet")).toMatch(/\(FORMAT parquet, USE_TMP_FILE false\)$/);
    expect(copySql(db, "from t", "a.json")).toMatch(/\(FORMAT json, USE_TMP_FILE false\)$/);
  });

  test("a statement that is not a query cannot be saved, and DuckDB says so", async () => {
    const said = await failed(kept(copySql(db, "set threads = 1", join(tmpdir(), "never.csv"))));
    expect(said.kind).toBe("sql");
  });
});

describe("protocol", () => {
  test("requests are checked: file names, empty SQL, page bounds", () => {
    const ok = (request: unknown): boolean => ToWorker.safeParse({ id: 1, request }).success;
    expect(ok({ kind: "save", from: "from t", name: "wages.parquet" })).toBe(true);
    expect(ok({ kind: "save", from: 3, name: "wages.csv" })).toBe(true);
    expect(ok({ kind: "save", from: "from t", name: "wages.txt" })).toBe(false);
    expect(ok({ kind: "save", from: "from t", name: "../wages.parquet" })).toBe(false);
    expect(ok({ kind: "save", from: "  ", name: "wages.parquet" })).toBe(false);
    expect(ok({ kind: "query", sql: "  " })).toBe(false);
    expect(ok({ kind: "read", query: 1, offset: 0, limit: 0 })).toBe(false);
    expect(ok({ kind: "drop", request: 1 })).toBe(true);
    expect(ok({ kind: "start", site: "https://mcp.mallard.fish" })).toBe(false);
  });

  test("replies and progress parse, Values included, and anything else is not ours", () => {
    const page = { rows: [[1n, "x", null, [Number.NaN], { a: new Uint8Array(1) }]], stored: 1 };
    expect(Replies.read.parse({ ...page, done: true }).rows).toHaveLength(1);
    expect(Replies.read.safeParse({ rows: [[undefined]], stored: 1, done: true }).success).toBe(
      false,
    );
    expect(FromWorker.safeParse({ kind: "progress", id: 3, percent: 42.5 }).success).toBe(true);
    // duckdb-wasm's own progress message, were it ever posted, is not one of ours.
    expect(FromWorker.safeParse({ requestId: 0, type: 7, data: {} }).success).toBe(false);
  });
});
