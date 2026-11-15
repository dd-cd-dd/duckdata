// formatCell against what DuckDB really sends: each query runs in the real engine (the Node
// blocking build of the pinned package), its Arrow IPC stream is decoded by this package's
// apache-arrow exactly as the UI decodes a stored .arrows file, and every cell must come out as
// an exact string. Temporal values are also checked against DuckDB's own ::varchar text.

import { fileURLToPath } from "node:url";
import { type Table, tableFromIPC, type TypeMap } from "apache-arrow";
import {
  createDuckDB,
  type DuckDBConnection,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { beforeAll, describe, expect, it } from "vitest";
import { type CellText, formatCell, typeText } from "../../src/cells";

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

/** Run `sql` the way the worker does and decode header + chunks + EOS as the UI does. */
function stored(sql: string): Table<TypeMap> {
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
  return tableFromIPC<TypeMap>(bytes);
}

/** Every column of one row, by name. */
function row(table: Table<TypeMap>, index: number): Record<string, CellText> {
  return Object.fromEntries(
    table.schema.fields.map((field, col) => [field.name, formatCell(table.getChildAt(col), index)]),
  );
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
      tstz: "2024-01-02 03:04:05.5Z",
      tm: "12:34:56.789",
      iv1: "3 days 04:00:00",
      iv2: "2 months 00:00:01",
      l: "[1,2]",
      s: '{"a":1}',
      m: '{"k":1}',
      lbig: '["1152921504606846976"]',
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
      for (let i = 0; i < table.numRows; i += 1) {
        const duckdb: unknown = table.getChildAt(1)?.get(i);
        expect({ value: values[i], text: formatCell(table.getChildAt(0), i).text }).toEqual({
          value: values[i],
          text: duckdb,
        });
      }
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
    expect(formatCell(table.getChildAt(0), 5000)).toEqual({ text: "NULL", kind: "null" });
    expect(formatCell(null, 0)).toEqual({ text: "NULL", kind: "null" });
  });

  it("names each column's Arrow type", () => {
    const table = stored(
      "select 'x' s, 1::bigint i, 1.5::decimal(10,2) d, timestamptz '2024-01-01 00:00:00+00' tz, " +
        "[1] l, 'a'::enum('a') e",
    );
    expect(table.schema.fields.map((field) => typeText(field.type))).toEqual([
      "Utf8",
      "Int64",
      "Decimal[10e+2]",
      "Timestamp<MICROSECOND, UTC>",
      "List<Int32>",
      "Dictionary<Uint8, Utf8>",
    ]);
  });

  it("formats a zero-row result's columns without touching any row", () => {
    const table = stored("select 1 x where false");
    expect(table.numRows).toBe(0);
    expect(table.schema.fields.map((f) => f.name)).toEqual(["x"]);
  });
});
