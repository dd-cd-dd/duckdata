// The data layer's DuckDB work, on the real engine: the Node build of the same duckdb-wasm package
// the worker runs, through the same bindings interface: values exact, results paged whole, and
// DuckDB's own errors.

import { fileURLToPath } from "node:url";
import {
  createDuckDB,
  type DuckDBBindings,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { beforeAll, describe, expect, test } from "vite-plus/test";
import { execute, failure, Kept, memoryStore } from "./engine";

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
async function kept(sql: string): Promise<Kept> {
  const result = new Kept(memoryStore());
  await execute(db, conn, sql, result.sink, () => false);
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
});
