// The sidebar's DuckDB, in a Web Worker of its own so no query ever blocks the page. engine.ts
// starts it from a blob: (Vite's ?worker&inline, a classic script: Chromium will not run a module
// worker from a blob: in a sandboxed frame). It boots duckdb-wasm's blocking build on this thread,
// loads the pinned extensions, attaches the lake read-only as `lake`, then answers each
// `{id, sql, limit}` in turn with the first `limit` rows. Nothing here can stop a running query:
// the page stops one by terminating this worker and starting another.

import {
  BROWSER_RUNTIME,
  createDuckDB,
  type DuckDBConnection,
  PACKAGE_VERSION,
  VoidLogger,
} from "duckdb-blocking";
import {
  DataType,
  DateUnit,
  type Field,
  MapRow,
  Precision,
  StructRow,
  TimeUnit,
  Type,
  Vector,
} from "apache-arrow";
import type { Cell, Column, Reply, Request } from "./protocol";

/** DuckDB's engine and pinned extensions, as the duckdata-mcp Pages site serves them. */
const DUCKDB = "https://mcp.mallard.fish/duckdb/";
/** The published lake: catalog.duckdb and its data files under duckdata/. */
const LAKE = "https://lake.mallard.fish/";
/** The extensions the engine's repository holds (the Pages site's /duckdb/), all loaded at boot. */
const EXTENSIONS = ["httpfs", "ducklake", "parquet", "json", "icu"] as const;
const DEFAULT_LIMIT = 1000;

/**
 * DuckDB with the lake attached. The engine is served gzipped (Pages refuses files over 25 MiB);
 * duckdb-wasm fetches its module by URL, so that one URL is answered with the inflated bytes.
 */
async function boot(): Promise<DuckDBConnection> {
  const base = `${DUCKDB}${PACKAGE_VERSION}/`;
  const zipped = await fetch(`${base}duckdb-base.wasm.gz`);
  if (!zipped.ok || zipped.body === null) {
    throw new Error(`${zipped.url} answered ${String(zipped.status)}`);
  }
  const wasm = await new Response(
    zipped.body.pipeThrough(new DecompressionStream("gzip")),
  ).arrayBuffer();
  const module = `${base}duckdb-base.wasm`;
  const network = globalThis.fetch;
  globalThis.fetch = (input, init) =>
    new Request(input).url === module
      ? Promise.resolve(new Response(wasm, { headers: { "Content-Type": "application/wasm" } }))
      : network(input, init);
  const db = await createDuckDB(
    { base: { mainModule: module, mainWorker: "" } },
    new VoidLogger(),
    BROWSER_RUNTIME,
  );
  await db.instantiate(() => undefined);
  globalThis.fetch = network;
  // Decimals as doubles and timestamps as milliseconds: values structured clone carries as is.
  db.open({ query: { castDecimalToDouble: true, castTimestampToDate: true } });
  const conn = db.connect();
  for (const sql of [
    // The wasm heap tops out at 4 GiB, and spilling would fill the tab's memory instead.
    "SET memory_limit = '2GB'",
    "SET max_temp_directory_size = '0GB'",
    `SET custom_extension_repository = '${base.slice(0, -1)}'`,
    ...EXTENSIONS.map((name) => `LOAD ${name}`),
    "SET TimeZone = 'UTC'",
    `ATTACH 'ducklake:${LAKE}catalog.duckdb' AS lake ` +
      `(READ_ONLY, DATA_PATH '${LAKE}duckdata/', OVERRIDE_DATA_PATH true)`,
  ]) {
    conn.query(sql);
  }
  return conn;
}

/** A column's type as DuckDB writes it, from the Arrow type DuckDB sent it as. */
function typeName(type: unknown): string {
  const of = (field: Field | undefined): string => typeName(field?.type);
  if (DataType.isBool(type)) return "BOOLEAN";
  if (DataType.isInt(type)) {
    const name = { 8: "TINYINT", 16: "SMALLINT", 32: "INTEGER", 64: "BIGINT" }[type.bitWidth];
    return type.isSigned ? name : `U${name}`;
  }
  if (DataType.isFloat(type)) return type.precision === Precision.SINGLE ? "FLOAT" : "DOUBLE";
  if (DataType.isDecimal(type)) return type.scale === 0 ? "HUGEINT" : "DECIMAL";
  if (DataType.isUtf8(type) || DataType.isLargeUtf8(type) || DataType.isDictionary(type)) {
    return "VARCHAR";
  }
  if (DataType.isBinary(type) || DataType.isLargeBinary(type)) return "BLOB";
  if (DataType.isDate(type)) return type.unit === DateUnit.DAY ? "DATE" : "TIMESTAMP";
  if (DataType.isTime(type)) return "TIME";
  if (DataType.isInterval(type)) return "INTERVAL";
  if (DataType.isList(type)) return `${of(type.children[0])}[]`;
  if (DataType.isStruct(type)) {
    return `STRUCT(${type.children.map((field) => `${field.name} ${of(field)}`).join(", ")})`;
  }
  if (DataType.isMap(type)) return `MAP(${typeName(type.keyType)}, ${typeName(type.valueType)})`;
  const id: unknown = type instanceof DataType ? type.typeId : undefined;
  return (typeof id === "number" ? Type[id]?.toUpperCase() : undefined) ?? "UNKNOWN";
}

/** A time of day as DuckDB prints one: 10:11:12, or 10:11:12.5 with its fraction. */
function clock(micros: bigint): string {
  const sign = micros < 0n ? "-" : "";
  const abs = micros < 0n ? -micros : micros;
  const [h, m, s] = [abs / 3_600_000_000n, (abs / 60_000_000n) % 60n, (abs / 1_000_000n) % 60n];
  const fraction = String(abs % 1_000_000n)
    .padStart(6, "0")
    .replace(/0+$/, "");
  const two = (part: bigint): string => String(part).padStart(2, "0");
  return `${sign}${two(h)}:${two(m)}:${two(s)}${fraction === "" ? "" : `.${fraction}`}`;
}

/**
 * An INTERVAL as DuckDB prints one (1 year 2 months 3 days 04:05:06): DuckDB sends it as Arrow's
 * month-day-nano, which Arrow 17 cannot read, so it is read from its raw int32s (months, days,
 * then nanoseconds as a low and a high half).
 */
function interval(values: Int32Array, at: number): string {
  const [months = 0, days = 0, low = 0, high = 0] = values.subarray(4 * at, 4 * at + 4);
  const micros = ((BigInt(high) << 32n) | BigInt(low >>> 0)) / 1000n;
  const part = (n: number, unit: string): string[] =>
    n === 0 ? [] : [`${String(n)} ${unit}${Math.abs(n) === 1 ? "" : "s"}`];
  const parts = [
    ...part(Math.trunc(months / 12), "year"),
    ...part(months % 12, "month"),
    ...part(days, "day"),
    ...(micros === 0n ? [] : [clock(micros)]),
  ];
  return parts.length === 0 ? "00:00:00" : parts.join(" ");
}

/**
 * A cell as plain data: scalars as Arrow reads them (BIGINT as bigint), dates, times and
 * timestamps as text, a blob as DuckDB prints one, and lists, structs and maps as arrays and
 * objects, each item read by its own type.
 */
function cell(value: unknown, type: unknown): Cell {
  if (value === null || value === undefined) return null;
  // A TIMESTAMP is a date in milliseconds at the top level (castTimestampToDate), and a timestamp
  // in milliseconds within a list or struct.
  if (typeof value === "number" && (DataType.isDate(type) || DataType.isTimestamp(type))) {
    const iso = new Date(value).toISOString();
    return DataType.isDate(type) && type.unit === DateUnit.DAY
      ? iso.slice(0, 10)
      : iso.replace("T", " ").replace(/(\.000)?Z$/, "");
  }
  if ((typeof value === "number" || typeof value === "bigint") && DataType.isTime(type)) {
    const raw = BigInt(value);
    return clock(
      type.unit === TimeUnit.NANOSECOND ? raw / 1000n : raw * 10n ** BigInt(6 - 3 * type.unit),
    );
  }
  if (
    typeof value === "boolean" ||
    typeof value === "number" ||
    typeof value === "bigint" ||
    typeof value === "string"
  ) {
    return value;
  }
  if (value instanceof Uint8Array) {
    return Array.from(value, (byte) => `\\x${byte.toString(16).padStart(2, "0")}`).join("");
  }
  // HUGEINT (a DECIMAL of scale 0 to Arrow), and a DECIMAL within a list or struct, arrive as an
  // Arrow BigNum: a Uint32Array that prints as its unscaled digits.
  if (value instanceof Uint32Array) {
    const unscaled = BigInt(value.toString());
    const scale = DataType.isDecimal(type) ? type.scale : 0;
    return scale === 0 ? unscaled : Number(unscaled) / 10 ** scale;
  }
  if (value instanceof StructRow && DataType.isStruct(type)) {
    const fields: Record<string, unknown> = value.toJSON();
    return Object.fromEntries(
      type.children.map((field) => [field.name, cell(fields[field.name], field.type)]),
    );
  }
  if (value instanceof MapRow && DataType.isMap(type)) {
    const entries: Record<string, unknown> = value.toJSON();
    return Object.fromEntries(
      Object.entries(entries).map(([key, item]) => [key, cell(item, type.valueType)]),
    );
  }
  // A list's items read one by one (toArray would hand back a timestamp's raw microseconds).
  const items: unknown = value instanceof Vector ? Array.from<unknown>(value) : value;
  if (Array.isArray(items) || ArrayBuffer.isView(items)) {
    const of: unknown = DataType.isList(type) ? type.children[0]?.type : undefined;
    return Array.from(Object.values(items), (item) => cell(item, of));
  }
  if (typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, item]) => [key, cell(item, undefined)]),
    );
  }
  return null; // a function or a symbol, which Arrow never hands back
}

/**
 * The first `limit` rows of `sql`, streamed so a huge result is never made whole. The stream left
 * open is closed by the next query's send (a blocking `query` would refuse to run beside it).
 */
async function run(conn: DuckDBConnection, { sql, limit = DEFAULT_LIMIT }: Request) {
  // A sync reader: open() reads the schema, which closing the reader (the loop's break) clears.
  const reader = (await conn.send(sql, true)).open();
  const fields: readonly Field[] = reader.schema.fields;
  const types = fields.map((field): unknown => field.type);
  const rows: Cell[][] = [];
  let truncated = false;
  for (const batch of reader) {
    const vectors = types.map((_, i) => {
      const vector: unknown = batch.getChildAt(i);
      return vector instanceof Vector ? vector : undefined;
    });
    for (let row = 0; row < batch.numRows && !truncated; row++) {
      truncated = rows.length === limit;
      if (!truncated) {
        rows.push(
          types.map((type, i) => {
            const raw: unknown = vectors[i]?.data[0]?.values;
            return DataType.isInterval(type) && raw instanceof Int32Array
              ? interval(raw, row)
              : cell(vectors[i]?.get(row), type);
          }),
        );
      }
    }
    if (truncated) break;
  }
  const columns: Column[] = fields.map((field, i) => ({
    name: field.name,
    type: typeName(types[i]),
  }));
  return { columns, rows, truncated };
}

/**
 * What went wrong, as DuckDB prints it ("Parser Error: syntax error at or near ..."): some of its
 * errors reach JavaScript as JSON of the parts instead.
 */
function message(error: unknown): string {
  const text = error instanceof Error ? error.message : String(error);
  try {
    const parts: unknown = JSON.parse(text);
    if (
      typeof parts === "object" &&
      parts !== null &&
      "exception_type" in parts &&
      "exception_message" in parts
    ) {
      return `${String(parts.exception_type)} Error: ${String(parts.exception_message)}`;
    }
  } catch {
    // Not JSON: DuckDB's own words already.
  }
  return text;
}

const started = boot();
/** One query at a time, in the order asked: the worker has one connection. */
let queue = Promise.resolve();

addEventListener("message", ({ data }: MessageEvent<Request>) => {
  queue = queue.then(async () => {
    let reply: Reply;
    try {
      reply = { id: data.id, ok: true, ...(await run(await started, data)) };
    } catch (error) {
      reply = {
        id: data.id,
        ok: false,
        error: message(error),
      };
    }
    postMessage(reply);
  });
});
