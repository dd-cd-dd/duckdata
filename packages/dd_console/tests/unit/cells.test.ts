// formatCell against what DuckDB really sends: each query runs in the real engine (the Node
// blocking build of the pinned package), its Arrow IPC stream is decoded by this package's
// apache-arrow exactly as the UI decodes a stored .arrows file, and every cell must come out as
// an exact string. Temporal values are also checked against DuckDB's own ::varchar text.

import { fileURLToPath } from "node:url";
import { type DataType, type Table, tableFromIPC, type TypeMap } from "apache-arrow";
import {
  createDuckDB,
  type DuckDBConnection,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { beforeAll, describe, expect, it } from "vitest";
import {
  type CellText,
  columnCell,
  columnsOf,
  formatCell,
  textSegments,
  typeText,
} from "../../src/cells";
import { rowsFromStream } from "../../src/store";

const DIST = new URL("../../node_modules/@duckdb/duckdb-wasm/dist/", import.meta.url);
const EOS = new Uint8Array([0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0]);

let conn: DuckDBConnection;

beforeAll(async () => {
  const db = await createDuckDB(
    { base: { mainModule: fileURLToPath(new URL("duckdb-base.wasm", DIST)), mainWorker: "" } },
    new VoidLogger(),
    NODE_RUNTIME,
  );
  await db.instantiate(() => undefined);
  db.open({});
  conn = db.connect();
});

/** Run `sql` the way the worker does: the bytes of its .arrows file, header + chunks + EOS. */
function storedBytes(sql: string): Uint8Array<ArrayBuffer> {
  const chunks = conn.useUnsafe((b, c) => {
    let header = b.startPendingQuery(c, sql, true);
    while (header === null) {
      header = b.pollPendingQuery(c);
    }
    const out = [header];
    for (;;) {
      const chunk = b.fetchQueryResults(c);
      if (chunk !== null && chunk.length === 0) {
        return [...out, EOS];
      }
      if (chunk !== null) {
        out.push(chunk);
      }
    }
  });
  const bytes = new Uint8Array(chunks.reduce((n, chunk) => n + chunk.length, 0));
  let at = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, at);
    at += chunk.length;
  }
  return bytes;
}

/** Run `sql` the way the worker does and decode the whole stored result. */
function stored(sql: string): Table<TypeMap> {
  return tableFromIPC<TypeMap>(storedBytes(sql));
}

/** Every column of one row, by name, as the results table shows it. */
function row(table: Table<TypeMap>, index: number): Record<string, CellText> {
  return Object.fromEntries(
    columnsOf(table).map((column) => [column.name, columnCell(column, index)]),
  );
}

/** Column `index` of `table`, which must exist. */
function columnAt(table: Table<TypeMap>, index: number) {
  const column = table.getChildAt<DataType>(index);
  if (column === null) {
    throw new Error(`no column ${String(index)}`);
  }
  return column;
}

/**
 * For `select v, v::varchar t …`: each row's [formatCell of v, DuckDB's own text], read from
 * `table` from row `from` on (a page's table, or the whole result).
 */
function againstDuckDB(table: Table<TypeMap>, from = 0, count = table.numRows - from) {
  const values = columnAt(table, 0);
  const texts = columnAt(table, 1);
  return Array.from({ length: count }, (_, i) => {
    const duckdb: unknown = texts.get(from + i);
    return [formatCell(values, from + i).text, String(duckdb)];
  });
}

describe("formatCell", () => {
  it("formats one row of every type exactly", () => {
    const table = stored(`select
      1.23::decimal(10,2) d2,
      -1::decimal(38,10) d38,
      0.05::decimal(4,3) dsmall,
      170141183460469231731687303715884105727::hugeint huge,
      -170141183460469231731687303715884105727::hugeint - 1 hugemin,
      170141183460469231731687303715884105727::uhugeint uhuge,
      340282366920938463463374607431768211455::uhugeint uhugetop,
      (2^62)::bigint big,
      -9223372036854775807::bigint - 1 bigmin,
      42::tinyint i8, 65535::usmallint u16, 3.5::float f32, 0.1::double f64,
      date '2024-02-29' d,
      timestamp '2024-01-02 03:04:05.123456' ts,
      timestamp_ns '2024-01-02 03:04:05.123456789' tsns,
      timestamp_ms '2024-01-02 03:04:05.120' tsms,
      timestamp_s '2024-01-02 03:04:05' tss,
      timestamptz '2024-01-02 03:04:05.5+00' tstz,
      time '12:34:56.789' tm,
      interval '3 days 4 hours' iv1,
      interval '2 months 1 second' iv2,
      [1, 2] l, {'a': 1} s, map{'k': 1} m, [1::bigint << 60] lbig,
      '\\xAB'::blob bl, repeat('\\x00', 70)::blob blong,
      '6ba7b810-9dad-11d1-80b4-00c04fd430c8'::uuid u,
      true t, false f, NULL::int n, 'it''s' txt, 'b'::enum('a', 'b') e`);
    const cells = row(table, 0);
    const text = Object.fromEntries(Object.entries(cells).map(([k, v]) => [k, v.text]));
    expect(text).toEqual({
      d2: "1.23",
      d38: "-1.0000000000",
      dsmall: "0.050",
      huge: "170141183460469231731687303715884105727",
      hugemin: "-170141183460469231731687303715884105728",
      uhuge: "170141183460469231731687303715884105727",
      // Known limit: DuckDB sends UHUGEINT as a signed Decimal(38,0) with no unsigned marker, so
      // values of 2^127 and above arrive with the sign bit set and cannot be told apart from
      // negative HUGEINTs. Pinned so an upstream fix shows up here.
      uhugetop: "-1",
      big: "4611686018427387904",
      bigmin: "-9223372036854775808",
      i8: "42",
      u16: "65535",
      f32: "3.5",
      f64: "0.1",
      d: "2024-02-29",
      ts: "2024-01-02 03:04:05.123456",
      tsns: "2024-01-02 03:04:05.123456789",
      tsms: "2024-01-02 03:04:05.12",
      tss: "2024-01-02 03:04:05",
      tstz: "2024-01-02 03:04:05.5+00",
      tm: "12:34:56.789",
      iv1: "3 days 04:00:00",
      iv2: "2 months 00:00:01",
      l: "[1, 2]",
      s: "{'a': 1}",
      m: "{k=1}",
      lbig: "[1152921504606846976]",
      bl: "\\xAB",
      blong: `${"\\x00".repeat(64)}… (70 bytes)`,
      u: "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
      t: "true",
      f: "false",
      n: "NULL",
      txt: "it's",
      e: "b",
    });
    const kinds = Object.fromEntries(Object.entries(cells).map(([k, v]) => [k, v.kind]));
    for (const numeric of ["d2", "d38", "huge", "uhuge", "big", "i8", "u16", "f32", "f64"]) {
      expect(kinds[numeric]).toBe("number");
    }
    for (const textual of ["d", "ts", "tm", "iv1", "l", "bl", "u", "t", "txt", "e"]) {
      expect(kinds[textual]).toBe("text");
    }
    expect(cells["n"]).toEqual({ text: "NULL", kind: "null" });
  });

  it("prints dates, timestamps, times and intervals as DuckDB's own text does", () => {
    const cases = {
      date: [
        "date '2024-02-29'",
        "date '1970-01-01'",
        "date '1969-12-31'",
        "date '0001-01-01'",
        "date '-0044-03-15'",
        "date '5881580-07-10'",
        "'infinity'::date",
        "'-infinity'::date",
      ],
      timestamp: [
        "timestamp '2024-01-02 03:04:05'",
        "timestamp '1960-01-02 03:04:05.5'",
        "timestamp '1969-12-31 23:59:59.999999'",
        "timestamp '0001-01-01 00:00:00'",
        "timestamp '-0044-03-15 12:00:00'",
        "timestamp '294000-01-01 00:00:00'",
        "'infinity'::timestamp",
        "'-infinity'::timestamp",
      ],
      timestamp_ns: [
        "timestamp_ns '1969-12-31 23:59:59.000000001'",
        "timestamp_ns '2262-04-10 01:02:03.123456789'",
      ],
      // UTC, and the engine runs in TimeZone UTC, so DuckDB's own text ends in +00.
      timestamptz: [
        "timestamptz '2024-01-02 03:04:05.5+00'",
        "timestamptz '1969-12-31 23:59:59+00'",
        "'infinity'::timestamptz",
      ],
      // No integer digits: DuckDB prints .5, not 0.5.
      "decimal(1,1)": ["0.5", "-0.5", "0"],
      "decimal(2,2)": ["0.05", "-0.05", "0.99"],
      "decimal(18,18)": ["0.5"],
      "decimal(38,38)": ["-0.000000000000000000000000000000000001"],
      "decimal(3,2)": ["0.5", "-0.05"],
      time: ["time '00:00:00'", "time '23:59:59.999999'", "time '01:02:03.1'"],
      interval: [
        "interval '3 days 4 hours'",
        "interval '2 months 1 second'",
        "interval '1 year 1 month 1 day'",
        "interval '-1 day -2 hours'",
        "interval '14 months 0.5 seconds'",
        "interval '0 seconds'",
        "interval '-1 microsecond'",
        "interval '100 hours'",
        "interval '-13 months'",
        "interval '1 year'",
        "interval '-2 years -1 day'",
      ],
    };
    for (const [type, values] of Object.entries(cases)) {
      const table = stored(
        `select v, v::varchar t from (values ${values.map((value) => `(${value}::${type})`).join(", ")}) x(v)`,
      );
      expect(table.numRows).toBe(values.length);
      expect(againstDuckDB(table).map(([text], i) => [values[i], text])).toEqual(
        againstDuckDB(table).map(([, duckdb], i) => [values[i], duckdb]),
      );
    }
  });

  it("finds rows in later chunks by absolute index", () => {
    const table = stored(
      "select range::int n, timestamp '2000-01-01' + to_microseconds(range) ts, " +
        "interval (range) day iv, case when range % 2 = 0 then null else range end odd " +
        "from range(5000)",
    );
    expect(table.numRows).toBe(5000);
    expect(table.getChildAt(0)?.data.length).toBeGreaterThan(1);
    expect(row(table, 4999)).toEqual({
      n: { text: "4999", kind: "number" },
      ts: { text: "2000-01-01 00:00:00.004999", kind: "text" },
      iv: { text: "4999 days", kind: "text" },
      odd: { text: "4999", kind: "number" },
    });
    expect(row(table, 2048)["ts"]?.text).toBe("2000-01-01 00:00:00.002048");
    expect(row(table, 4998)["odd"]).toEqual({ text: "NULL", kind: "null" });
    // A row outside the column is a bug, never a NULL.
    expect(() => formatCell(columnAt(table, 0), 5000)).toThrow(RangeError);
    expect(() => formatCell(columnAt(table, 0), -1)).toThrow(RangeError);
  });

  it("names each column's Arrow type", () => {
    const table = stored(
      "select 'x' s, 1::bigint i, 1.5::decimal(10,2) d, timestamptz '2024-01-01 00:00:00+00' tz, " +
        "[1] l, 'a'::enum('a') e",
    );
    expect(table.schema.fields.map((field) => typeText(field.type))).toEqual([
      "Utf8",
      "Int64",
      "Decimal(10,2)",
      "Timestamp<MICROSECOND, UTC>",
      "List<Int32>",
      "Dictionary<Uint8, Utf8>",
    ]);
  });

  it("names nested decimals as DuckDB writes them, not as Arrow's Decimal[5e+2]", () => {
    const table = stored(
      "select [1.25::decimal(5,2), -0.5::decimal(2,1)] l, {'x': 0.5::decimal(1,1)} s, " +
        "[1::hugeint] h, map {'a': 1.5::decimal(3,1)} m, [1.5, 2.5]::decimal(3,1)[2] a",
    );
    expect(table.schema.fields.map((field) => typeText(field.type))).toEqual([
      "List<Decimal(5,2)>",
      "Struct<{x:Decimal(1,1)}>",
      "List<Decimal(38,0)>",
      "Map<{key:Utf8, value:Decimal(3,1)}>",
      "FixedSizeList[2]<Decimal(3,1)>",
    ]);
  });

  it("prints BLOBs as DuckDB does: printable ASCII as itself, other bytes and \\ \" ' as \\xHH", () => {
    const blobs = [
      "'abc'::blob",
      "'a\\x00b'::blob",
      "'\\x41\\x7F\\x80'::blob",
      "'\\x5C\\x22\\x27\\x20\\x7E\\x61'::blob",
      "['hi'::blob]",
      "{'k': 'x\\x01'::blob}",
    ];
    const cells = blobs.map((blob) =>
      againstDuckDB(stored(`select ${blob} v, ${blob}::varchar t`)),
    );
    expect(cells).toEqual([
      [["abc", "abc"]],
      [["a\\x00b", "a\\x00b"]],
      [["A\\x7F\\x80", "A\\x7F\\x80"]],
      [["\\x5C\\x22\\x27 ~a", "\\x5C\\x22\\x27 ~a"]],
      [["[hi]", "[hi]"]],
      [["{'k': 'x\\\\x01'}", "{'k': 'x\\\\x01'}"]],
    ]);
  });

  it("prints FLOAT and DOUBLE as DuckDB's own text does", () => {
    const doubles = [
      "0.1",
      "1.0",
      "-0.0",
      "'nan'",
      "'inf'",
      "'-inf'",
      "1e16",
      "1e15",
      "9999999999999998",
      "123456789012345.6",
      "1e-5",
      "0.0001",
      "0.000123",
      "1.5e300",
      "2.5e-7",
      "-41.0",
      "151.0",
      "5e-324",
      "1.7976931348623157e308",
    ];
    const reals = ["0.1", "1.0", "3.4e38", "1e10", "16777216", "1e-7", "123.456", "-0.0", "0.3"];
    for (const [type, values] of [
      ["double", doubles],
      ["real", reals],
    ] as const) {
      const table = stored(
        `select v, v::varchar t from (values ${values.map((value) => `(${value}::${type})`).join(", ")}) x(v)`,
      );
      const pairs = againstDuckDB(table);
      expect(pairs.map(([ours]) => ours)).toEqual(pairs.map(([, duckdb]) => duckdb));
    }
    expect(formatCell(columnAt(stored("select 41.0::double d"), 0), 0)).toEqual({
      text: "41.0",
      kind: "number",
    });
  });

  it("prints LIST, STRUCT and MAP values item by item as DuckDB's own text does", () => {
    const values = [
      "[1.5::decimal(4,2)]",
      "{'d': 12.34::decimal(10,2)}",
      "[date '2024-01-01']",
      "[timestamp '2024-01-01 01:02:03']",
      "[interval 1 day]",
      "[interval '1 day 1 hour', interval '-13 months']",
      "[1, 2, NULL]",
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
    ];
    for (const value of values) {
      const pairs = againstDuckDB(stored(`select ${value} v, (${value})::varchar t`));
      expect({ value, text: pairs[0]?.[0] }).toEqual({ value, text: pairs[0]?.[1] });
    }
  });

  it("formats every page of a stored result the same as the whole result", async () => {
    // Pages start mid-batch (DuckDB sends 2,048-row batches) and far into the file.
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
        `select v, v::varchar t from (select ${expression} v from range(5000))`,
      );
      for (const first of [0, 1000, 2000, 3000, 4500]) {
        const page = await rowsFromStream(new Blob([file]).stream(), first, 1000);
        const count = Math.min(1000, 5000 - first);
        const pairs = againstDuckDB(page.table, page.skip, count);
        expect({ expression, first, ours: pairs.map(([ours]) => ours) }).toEqual({
          expression,
          first,
          ours: pairs.map(([, duckdb]) => duckdb),
        });
      }
    }
  });

  it("shows NULL in a column of type NULL", () => {
    expect(row(stored("select null n, null::int ni"), 0)).toEqual({
      n: { text: "NULL", kind: "null" },
      ni: { text: "NULL", kind: "null" },
    });
  });

  it("says a BIGNUM is not decoded instead of showing its bytes", () => {
    const table = stored(
      "select '123456789012345678901234567890'::bignum b union all select null::bignum",
    );
    const [column] = columnsOf(table);
    expect(column?.type).toBe("BIGNUM (not decoded)");
    expect(row(table, 0)["b"]).toEqual({
      text: "(BIGNUM: cast to varchar to view)",
      kind: "text",
    });
    expect(row(table, 1)["b"]).toEqual({ text: "NULL", kind: "null" });
  });

  it("pins the types DuckDB sends with no marker (README: Cells)", () => {
    // Known limits, pinned so an upstream fix shows up here: TIMETZ arrives as a plain TIME
    // (its offset dropped) and BIT as BLOB bytes.
    const table = stored("select timetz '12:34:56+02' tz, '101'::bit b");
    expect(row(table, 0)).toEqual({
      tz: { text: "12:34:56", kind: "text" },
      b: { text: "\\x05\\xFD", kind: "text" },
    });
    expect(columnsOf(table).map((column) => column.type)).toEqual([
      "Time64<MICROSECOND>",
      "Binary",
    ]);
  });

  it("formats a zero-row result's columns without touching any row", () => {
    const table = stored("select 1 x where false");
    expect(table.numRows).toBe(0);
    expect(table.schema.fields.map((f) => f.name)).toEqual(["x"]);
  });
});

describe("textSegments", () => {
  it("keeps text without control characters whole, spaces included", () => {
    expect(textSegments("a  b")).toEqual([{ kind: "plain", text: "a  b" }]);
    expect(textSegments("   ")).toEqual([{ kind: "plain", text: "   " }]);
    expect(textSegments("")).toEqual([{ kind: "plain", text: "" }]);
  });

  it("spells out every control character as its own escape", () => {
    expect(textSegments("line1\nline2")).toEqual([
      { kind: "plain", text: "line1" },
      { kind: "escape", text: "\\n" },
      { kind: "plain", text: "line2" },
    ]);
    expect(textSegments("\t\r\u0001\u007f")).toEqual([
      { kind: "escape", text: "\\t" },
      { kind: "escape", text: "\\r" },
      { kind: "escape", text: "\\x01" },
      { kind: "escape", text: "\\x7F" },
    ]);
  });
});
