// formatCell against what DuckDB really sends: each query runs in the real engine, its Arrow IPC
// stream is decoded by this package's apache-arrow exactly as the UI decodes a stored .arrows file,
// and every cell must read as DuckDB's own ::varchar text, except where it deliberately cannot.

import type { DuckDBConnection } from "@duckdb/duckdb-wasm/blocking";
import { type DataType, type Table, tableFromIPC, type TypeMap, type Vector } from "apache-arrow";
import { beforeAll, describe, expect, it } from "vite-plus/test";
import { type CellText, columnCell, columnsOf, formatCell, textSegments } from "../../src/cells";
import { rowsFromStream } from "../../src/store";
import { connect, storedBytes } from "./duckdb";

let conn: DuckDBConnection;
beforeAll(async () => {
  conn = await connect();
});

const stored = (sql: string): Table<TypeMap> => tableFromIPC<TypeMap>(storedBytes(conn, sql));

function columnAt(table: Table<TypeMap>, index: number): Vector<DataType> {
  const column = table.getChildAt<DataType>(index);
  if (column === null) {
    throw new Error(`no column ${String(index)}`);
  }
  return column;
}

/** For a `select v, v::varchar t` table: [formatCell of v, DuckDB's text] for rows [from, from + count). */
function againstDuckDB(table: Table<TypeMap>, from: number, count: number): [string, string][] {
  const [values, texts] = [columnAt(table, 0), columnAt(table, 1)];
  return Array.from({ length: count }, (_, i) => {
    const duckdb: unknown = texts.get(from + i);
    return [formatCell(values, from + i).text, String(duckdb)];
  });
}

/** Values whose cell must be DuckDB's own text, each with the edge it covers where it is not plain. */
const SAME_AS_DUCKDB = [
  // Integers past 2^53, and HUGEINT, which arrives as Decimal(38,0).
  "(2^62)::bigint",
  "-9223372036854775807::bigint - 1",
  "170141183460469231731687303715884105727::hugeint",
  "-170141183460469231731687303715884105727::hugeint - 1",
  "65535::usmallint",
  // Decimals: the point inserted, never computed; no integer digits at DECIMAL(p,p).
  "1.23::decimal(10,2)",
  "-1::decimal(38,10)",
  "0.05::decimal(4,3)",
  "0.5::decimal(1,1)",
  "-0.05::decimal(2,2)",
  "0::decimal(1,1)",
  "0.5::decimal(18,18)",
  "-0.000000000000000000000000000000000001::decimal(38,38)",
  // Shortest round-trip digits, fixed for exponents -4 to 15, exponent form otherwise.
  ...[
    "0.1",
    "1.0",
    "-0.0",
    "'nan'",
    "'-inf'",
    "1e16",
    "1e15",
    "9999999999999998",
    "0.0001",
    "1e-5",
  ].map((x) => `${x}::double`),
  ...["0.000123", "1.5e300", "2.5e-7", "5e-324", "1.7976931348623157e308"].map(
    (x) => `${x}::double`,
  ),
  ...["0.1", "3.4e38", "16777216", "1e-7", "123.456"].map((x) => `${x}::real`),
  // Proleptic Gregorian, BC years, far future, infinities.
  "date '2024-02-29'",
  "date '1969-12-31'",
  "date '0001-01-01'",
  "date '-0044-03-15'",
  "date '5881580-07-10'",
  "'infinity'::date",
  "'-infinity'::date",
  "timestamp '1960-01-02 03:04:05.5'",
  "timestamp '1969-12-31 23:59:59.999999'",
  "timestamp '-0044-03-15 12:00:00'",
  "timestamp '294000-01-01 00:00:00'",
  "'infinity'::timestamp",
  "'-infinity'::timestamp",
  "timestamp_ns '1969-12-31 23:59:59.000000001'",
  "timestamp_ns '2262-04-10 01:02:03.123456789'",
  "timestamp_ms '2024-01-02 03:04:05.120'",
  "timestamp_s '2024-01-02 03:04:05'",
  // UTC, and the engine runs in TimeZone UTC, so DuckDB's own text ends in +00.
  "timestamptz '1969-12-31 23:59:59+00'",
  "'infinity'::timestamptz",
  "time '23:59:59.999999'",
  "time '01:02:03.1'",
  // MONTH_DAY_NANO: years split from months, negative parts, sub-second, zero.
  "interval '1 year 1 month 1 day'",
  "interval '-1 day -2 hours'",
  "interval '14 months 0.5 seconds'",
  "interval '0 seconds'",
  "interval '-1 microsecond'",
  "interval '100 hours'",
  "interval '-2 years -1 day'",
  // BLOB: printable ASCII as itself, other bytes and \ " ' as \xHH.
  "'a\\x00b'::blob",
  "'\\x41\\x7F\\x80'::blob",
  "'\\x5C\\x22\\x27\\x20\\x7E\\x61'::blob",
  "'6ba7b810-9dad-11d1-80b4-00c04fd430c8'::uuid",
  "'b'::enum('a', 'b')",
  // Nested values item by item, quoted only where DuckDB quotes.
  "[1.5::decimal(4,2)]",
  "{'d': 12.34::decimal(10,2)}",
  "[timestamp '2024-01-01 01:02:03']",
  "[interval '1 day 1 hour', interval '-13 months']",
  "['a', 'b c', NULL, '', ' x', 'null', 'a,b', 'it''s', 'back\\slash', '[x]']",
  "{'a': 'x', 'b': NULL, 'it''s': [1, 2]}",
  "map{'k': 1, 'j': NULL}",
  "map{'a b': 'c,d'}",
  "[[1, 2], [3], []]",
  "[{'a': [1]}, NULL]",
  "[1.5::double, 2.0, 1e16]",
  "[true, false, NULL]",
  "array_value(1, 2)",
  "[time '01:02:03']",
  "[]::int[]",
  "['hi'::blob]",
  "{'k': 'x\\x01'::blob}",
  "[1::bigint << 60]",
];

describe("formatCell", () => {
  it("prints every value as DuckDB's own ::varchar does", () => {
    const cells = SAME_AS_DUCKDB.map((value) => {
      const [pair] = againstDuckDB(stored(`select ${value} v, (${value})::varchar t`), 0, 1);
      return { value, ours: pair?.[0], duckdb: pair?.[1] };
    });
    expect(cells.map(({ value, ours }) => [value, ours])).toEqual(
      cells.map(({ value, duckdb }) => [value, duckdb]),
    );
  });

  it("reads every page of a stored result as DuckDB prints the same rows", async () => {
    // DuckDB sends 2,048-row batches: pages start mid-batch, straddle two, and end short.
    const expressions = [
      "date '2000-01-01' + range::int",
      "timestamp '2000-01-01' + to_microseconds(range * 1000003)",
      "time '00:00:00' + to_microseconds(range * 17000001)",
      "interval (range) day + to_microseconds(range * 3)",
      "[interval (range) day, NULL]",
      "{'d': date '2000-01-01' + range::int}",
    ];
    for (const expression of expressions) {
      const file = storedBytes(
        conn,
        `select v, v::varchar t from (select ${expression} v from range(5000))`,
      );
      for (const first of [1000, 2000, 4500]) {
        const page = await rowsFromStream(new Blob([file]).stream(), first, 1000);
        const pairs = againstDuckDB(page.table, page.skip, Math.min(1000, 5000 - first));
        expect({ expression, first, ours: pairs.map(([ours]) => ours) }).toEqual({
          expression,
          first,
          ours: pairs.map(([, duckdb]) => duckdb),
        });
      }
    }
  });

  it("aligns numbers, marks NULL, cuts long BLOBs, and pins what DuckDB sends unmarked", () => {
    const table = stored(`select 1.5::decimal(3,1) d, 42::tinyint i, 0.1::double f,
      170141183460469231731687303715884105727::uhugeint uhuge, 'x' s, date '2024-01-01' dt,
      null n, null::int ni, repeat('\\x00', 70)::blob blong,
      340282366920938463463374607431768211455::uhugeint uhugetop,
      timetz '12:34:56+02' tz, '101'::bit b`);
    const row = Object.fromEntries(columnsOf(table).map((c) => [c.name, columnCell(c, 0)]));
    const number = (text: string): CellText => ({ text, kind: "number" });
    const text = (t: string): CellText => ({ text: t, kind: "text" });
    const NULL: CellText = { text: "NULL", kind: "null" };
    expect(row).toEqual({
      d: number("1.5"),
      i: number("42"),
      f: number("0.1"),
      uhuge: number("170141183460469231731687303715884105727"),
      s: text("x"),
      dt: text("2024-01-01"),
      n: NULL,
      ni: NULL,
      blong: text(`${"\\x00".repeat(64)}… (70 bytes)`),
      // Known limits, pinned so an upstream fix shows up here (README: Cells): UHUGEINT arrives as
      // a signed Decimal(38,0) with no unsigned marker, so 2^127 and above read as negative;
      // TIMETZ arrives as a plain TIME, its offset dropped; BIT arrives as BLOB bytes.
      uhugetop: number("-1"),
      tz: text("12:34:56"),
      b: text("\\x05\\xFD"),
    });
    // A row outside the column is a bug, never a NULL.
    expect(() => formatCell(columnAt(table, 0), 1)).toThrow(RangeError);
  });

  it("says a BIGNUM is not decoded instead of showing its bytes", () => {
    const [column] = columnsOf(
      stored("select '1234567890123456789012'::bignum b union all select null"),
    );
    expect(
      column === undefined ? [] : [column.type, columnCell(column, 0), columnCell(column, 1)],
    ).toEqual([
      "BIGNUM (not decoded)",
      { text: "(BIGNUM: cast to varchar to view)", kind: "text" },
      { text: "NULL", kind: "null" },
    ]);
  });

  it("names column types as Arrow does, with every decimal written as DuckDB writes it", () => {
    const table = stored(
      "select 1.5::decimal(10,2) d, timestamptz '2024-01-01 00:00:00+00' tz, 'a'::enum('a') e, " +
        "[1.25::decimal(5,2)] l, {'x': 0.5::decimal(1,1)} s, [1::hugeint] h, " +
        "map {'a': 1.5::decimal(3,1)} m, [1.5, 2.5]::decimal(3,1)[2] a",
    );
    expect(columnsOf(table).map((column) => column.type)).toEqual([
      "Decimal(10,2)",
      "Timestamp<MICROSECOND, UTC>",
      "Dictionary<Uint8, Utf8>",
      "List<Decimal(5,2)>",
      "Struct<{x:Decimal(1,1)}>",
      "List<Decimal(38,0)>",
      "Map<{key:Utf8, value:Decimal(3,1)}>",
      "FixedSizeList[2]<Decimal(3,1)>",
    ]);
  });
});

it("textSegments spells out every control character as its own escape, spaces kept", () => {
  expect([
    textSegments("a  b"),
    textSegments(""),
    textSegments("x\ny"),
    textSegments("\t\r\u0001\u007f"),
  ]).toEqual([
    [{ kind: "plain", text: "a  b" }],
    [{ kind: "plain", text: "" }],
    [
      { kind: "plain", text: "x" },
      { kind: "escape", text: "\\n" },
      { kind: "plain", text: "y" },
    ],
    ["\\t", "\\r", "\\x01", "\\x7F"].map((t) => ({ kind: "escape", text: t })),
  ]);
});
