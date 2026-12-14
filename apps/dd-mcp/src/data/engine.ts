// What the worker does with DuckDB, written against duckdb-wasm's bindings interface alone, so the
// Node tests run it on the Node build of the same engine: run SQL and stream its Arrow IPC, keep a
// result for paging, and turn Arrow into the wire's Values (protocol.ts). Nothing here touches
// the DOM, OPFS or the worker's globals; src/data/worker/ supplies storage and messages.

import type { DuckDBBindings } from "@duckdb/duckdb-wasm/blocking";
import {
  type Data,
  DataType,
  makeVector,
  MessageReader,
  Precision,
  type Schema,
  tableFromIPC,
  TimeUnit,
  UnionMode,
} from "apache-arrow";
import { z } from "zod";
import { DUCKDB_EXTENSIONS } from "../site";
import type { Column, Failure, Page, Row, Value } from "./protocol";

/** A request's failure, with the Failure kind it reports as. */
export class Failed extends Error {
  constructor(
    readonly kind: Failure["kind"],
    message: string,
  ) {
    super(message);
  }
}

/**
 * What a request failed with, as a Failure. A DuckDB call's own error was made a Failed where it was
 * thrown (`duck`), so anything else that is not a trap or the browser's is the layer's own fault,
 * never the SQL's.
 */
export function failure(error: unknown): Failure {
  if (error instanceof Failed) return { kind: error.kind, message: error.message };
  if (error instanceof WebAssembly.RuntimeError) {
    return { kind: "engine", message: `DuckDB stopped (${error.message}); open the view again` };
  }
  if (typeof DOMException !== "undefined" && error instanceof DOMException) {
    // A drop while a save waited for another view to finish writing its file.
    if (error.name === "AbortError") {
      return { kind: "cancelled", message: "dropped while it waited for the file's lock" };
    }
    return { kind: "storage", message: `${error.name}: ${error.message}` };
  }
  return {
    kind: "internal",
    message: `the data layer failed: ${error instanceof Error ? error.message : String(error)}`,
  };
}

/**
 * Call DuckDB. What it throws is DuckDB refusing or failing the statement (`sql`, in DuckDB's own
 * words), but for a trap, which is the engine gone, and a saved file replaced under the query.
 */
export function duck<T>(call: () => T): T {
  try {
    return call();
  } catch (error) {
    if (error instanceof WebAssembly.RuntimeError || error instanceof Failed) throw error;
    const message = error instanceof Error ? error.message : String(error);
    // A saved file is read through a File snapshot, which the browser stops reading once another
    // view replaces or deletes the file (README.md, "Files, OPFS and several views").
    if (message.includes("NotReadableError")) {
      throw new Failed(
        "storage",
        `a saved file this query read was replaced or deleted by another view while it ran; run it again (${message})`,
      );
    }
    // startPendingQuery reports a parser error as JSON where every other call writes "Parser
    // Error: …"; both read the same here.
    const json = ((): unknown => {
      try {
        return JSON.parse(message);
      } catch {
        return undefined;
      }
    })();
    const parsed = DuckDBError.safeParse(json);
    const said = parsed.success
      ? `${parsed.data.exception_type} Error: ${parsed.data.exception_message}`
      : message;
    // DuckDB's remedy for a missing extension (INSTALL x; LOAD x) cannot work here: the view
    // loads extensions only from its own site, and the host's policy refuses any other.
    const hint = /\b(INSTALL|LOAD)\b|extension/i.test(said)
      ? `\nThis DuckDB runs in a browser view that has only the extensions ${DUCKDB_EXTENSIONS.join(", ")} and can reach only its own site: the lake and saved files.`
      : "";
    throw new Failed("sql", `${said}${hint}`);
  }
}

const DuckDBError = z.object({ exception_type: z.string(), exception_message: z.string() });

/** Let queued messages (a cancel, a read) run between two steps of a query. */
export const yieldToLoop = (): Promise<void> =>
  new Promise((resolve) => {
    const channel = new MessageChannel();
    channel.port1.onmessage = () => {
      channel.port1.close();
      resolve();
    };
    channel.port2.postMessage(null);
  });

/**
 * Run `sql` on connection `conn` and hand its Arrow IPC stream to `sink` as DuckDB makes it: the
 * schema message once, then each chunk (DuckDB's vectors of 2,048 rows, each carrying its own
 * dictionaries, so any chunk reads alone with the schema). DuckDB works between polls, and the
 * event loop runs between them, so `cancelled` is seen within one poll or chunk. A cancelled run
 * throws Failed("cancelled") and leaves the connection ready for the next.
 */
export async function execute(
  db: DuckDBBindings,
  conn: number,
  sql: string,
  sink: {
    readonly schema: (bytes: Uint8Array) => void;
    readonly chunk: (bytes: Uint8Array, rows: number) => void;
  },
  cancelled: () => boolean,
): Promise<void> {
  let schema = duck(() => db.startPendingQuery(conn, sql, true));
  try {
    while (schema === null) {
      await yieldToLoop();
      if (cancelled()) db.cancelPendingQuery(conn);
      schema = duck(() => db.pollPendingQuery(conn));
    }
  } catch (error) {
    throw cancelled() ? new Failed("cancelled", "cancelled while DuckDB ran it") : error;
  }
  sink.schema(schema);
  for (;;) {
    if (cancelled()) {
      // An unfinished stream blocks the connection ("Resource In Use") until a query after it is
      // drained, so one is: the stream's remaining chunks are never computed.
      let drained = db.startPendingQuery(conn, "select 1", false);
      while (drained === null) drained = db.pollPendingQuery(conn);
      while (db.fetchQueryResults(conn)?.length !== 0) await yieldToLoop();
      throw new Failed("cancelled", "cancelled while its rows were being stored");
    }
    const chunk = duck(() => db.fetchQueryResults(conn));
    if (chunk === null) {
      await yieldToLoop();
    } else if (chunk.length === 0) {
      return;
    } else {
      sink.chunk(chunk, chunkRows(chunk));
      await yieldToLoop();
    }
  }
}

/** Rows in a chunk's record batches, from the messages' headers alone. */
function chunkRows(chunk: Uint8Array): number {
  const reader = new MessageReader(chunk);
  let rows = 0;
  for (let message = reader.readMessage(); message !== null; message = reader.readMessage()) {
    reader.readMessageBody(message.bodyLength);
    if (message.isRecordBatch()) rows += message.header().length;
  }
  return rows;
}

/** Where a kept result's bytes live: an OPFS file in the browser, memory where there is none. */
export interface Store {
  readonly append: (bytes: Uint8Array) => void;
  readonly read: (at: number, length: number) => Uint8Array;
  readonly close: () => void;
}

/** A store in memory, for a worker without OPFS and for the tests. */
export function memoryStore(): Store {
  const parts: Uint8Array[] = [];
  let whole: Uint8Array = new Uint8Array(0);
  return {
    append: (bytes) => void parts.push(bytes.slice()),
    read: (at, length) => {
      if (parts.length > 0) {
        whole = concat([whole, ...parts]);
        parts.length = 0;
      }
      return whole.slice(at, at + length);
    },
    close: () => {
      parts.length = 0;
      whole = new Uint8Array(0);
    },
  };
}

const concat = (parts: readonly Uint8Array[]): Uint8Array => {
  const out = new Uint8Array(parts.reduce((bytes, part) => bytes + part.length, 0));
  let at = 0;
  for (const part of parts) {
    out.set(part, at);
    at += part.length;
  }
  return out;
};

/**
 * A query's result, kept whole for paging while DuckDB is still producing it: its IPC bytes in a
 * Store, and where each chunk starts and which rows it holds, so a page reads only the chunks it
 * covers, never the result from its start. `page` waits for rows not stored yet.
 */
export class Kept {
  private schemaBytes = 0;
  private readonly chunks: { at: number; bytes: number; first: number }[] = [];
  private stored = 0;
  /** Running until `end`; a failure once the query failed or the result was closed. */
  private outcome: "running" | "done" | Failure = "running";
  /** Pages waiting for rows, woken by every chunk and by the end. */
  private readonly waiting: (() => void)[] = [];
  private closed = false;
  rows = 0;
  columns: readonly Column[] = [];

  constructor(private readonly store: Store) {}

  /** The sink `execute` writes to. Once closed, it drops what still arrives. */
  readonly sink = {
    schema: (bytes: Uint8Array): void => {
      this.store.append(bytes);
      this.schemaBytes = bytes.length;
      this.stored = bytes.length;
      this.columns = columnsOf(tableFromIPC(bytes).schema);
    },
    chunk: (bytes: Uint8Array, rows: number): void => {
      if (this.outcome !== "running") return;
      this.store.append(bytes);
      this.chunks.push({ at: this.stored, bytes: bytes.length, first: this.rows });
      this.stored += bytes.length;
      this.rows += rows;
      this.wake();
    },
  };

  /** The query finished (`done`) or failed: pages stop waiting. */
  end(outcome: "done" | Failure): void {
    if (this.outcome === "running") this.outcome = outcome;
    this.wake();
  }

  /** Rows `offset` to `offset + limit`, once they are stored or the query has ended. */
  async page(offset: number, limit: number): Promise<Page> {
    await this.until(() => this.rows >= offset + limit);
    return { rows: this.read(offset, limit), stored: this.rows, done: this.outcome === "done" };
  }

  /**
   * The whole result, once the query has ended, one IPC stream per chunk that reads alone: the
   * schema, the chunk, and the end-of-stream marker DuckDB's stream does not carry. A result of no
   * rows is the schema alone. One chunk is read from the store at a time.
   */
  async ended(): Promise<Iterable<Uint8Array>> {
    await this.until(() => false);
    const schema = this.store.read(0, this.schemaBytes);
    const end = new Uint8Array([0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0]);
    const { chunks, store } = this;
    return (function* () {
      if (chunks.length === 0) yield concat([schema, end]);
      for (const chunk of chunks) yield concat([schema, store.read(chunk.at, chunk.bytes), end]);
    })();
  }

  /** Wait until `enough` or the query has ended; a query that failed fails the wait. */
  private async until(enough: () => boolean): Promise<void> {
    while (this.outcome === "running" && !enough()) {
      await new Promise<void>((resolve) => this.waiting.push(resolve));
    }
    if (this.outcome !== "running" && this.outcome !== "done") {
      throw new Failed(this.outcome.kind, this.outcome.message);
    }
  }

  /** Rows `offset` to `offset + limit` of those stored (fewer at the end), decoded chunk by chunk. */
  read(offset: number, limit: number): Row[] {
    const end = Math.min(offset + limit, this.rows);
    const out: Row[] = [];
    // The last chunk that starts at or before `offset`.
    let lo = 0;
    let hi = this.chunks.length - 1;
    while (lo < hi) {
      const mid = Math.ceil((lo + hi) / 2);
      if ((this.chunks[mid]?.first ?? 0) <= offset) lo = mid;
      else hi = mid - 1;
    }
    const schema = this.store.read(0, this.schemaBytes);
    for (let i = lo; i < this.chunks.length && out.length < end - offset; i++) {
      const chunk = this.chunks[i];
      if (chunk === undefined) break;
      const rows = decode(concat([schema, this.store.read(chunk.at, chunk.bytes)]));
      const from = Math.max(0, offset - chunk.first);
      out.push(...rows.slice(from, from + end - offset - out.length));
    }
    return out;
  }

  /** Free the rows. A page still waiting fails `cancelled`. */
  close(): void {
    this.end({ kind: "cancelled", message: "the query was dropped" });
    if (this.closed) return;
    this.closed = true;
    this.store.close();
  }

  private wake(): void {
    for (const resolve of this.waiting.splice(0)) resolve();
  }
}

/** Every row of an IPC stream (a schema message and record batches), as Values. */
export function decode(ipc: Uint8Array): Row[] {
  const table = tableFromIPC(ipc);
  const rows: Row[] = [];
  for (const batch of table.batches) {
    const cells = batch.data.children.map((data) => reader(data));
    for (let i = 0; i < batch.numRows; i++) rows.push(cells.map((cell) => cell(i)));
  }
  return rows;
}

/** A result's columns, from its schema. */
export const columnsOf = (schema: Schema): Column[] =>
  schema.fields.map((field) => ({
    name: field.name,
    type: typeName(field.type, field.metadata.get("ARROW:extension:metadata") ?? ""),
  }));

/**
 * An Arrow type as DuckDB names it. Arrow does not say which DuckDB type it stood for where
 * several share one Arrow type (README.md, "Values"); of DuckDB's extension types only BIGNUM
 * says so, in its field's metadata.
 */
function typeName(type: unknown, extension = ""): string {
  if (extension.includes('"bignum"')) return "BIGNUM";
  if (DataType.isNull(type)) return '"NULL"';
  if (DataType.isBool(type)) return "BOOLEAN";
  if (DataType.isInt(type)) {
    const name = { 8: "TINYINT", 16: "SMALLINT", 32: "INTEGER", 64: "BIGINT" }[type.bitWidth];
    return type.isSigned ? name : `U${name}`;
  }
  if (DataType.isFloat(type)) return type.precision === Precision.SINGLE ? "FLOAT" : "DOUBLE";
  if (DataType.isDecimal(type)) {
    return type.scale === 0 && type.precision === 38
      ? "HUGEINT"
      : `DECIMAL(${String(type.precision)},${String(type.scale)})`;
  }
  if (DataType.isUtf8(type) || DataType.isLargeUtf8(type) || DataType.isDictionary(type))
    return "VARCHAR";
  if (DataType.isBinary(type) || DataType.isLargeBinary(type) || DataType.isFixedSizeBinary(type))
    return "BLOB";
  if (DataType.isDate(type)) return "DATE";
  if (DataType.isTimestamp(type)) {
    return type.timezone ? "TIMESTAMP WITH TIME ZONE" : UNITS[type.unit].timestamp;
  }
  if (DataType.isTime(type)) return "TIME";
  if (DataType.isInterval(type)) return "INTERVAL";
  if (DataType.isList(type)) return `${typeName(type.children[0]?.type)}[]`;
  if (DataType.isFixedSizeList(type))
    return `${typeName(type.children[0]?.type)}[${String(type.listSize)}]`;
  if (DataType.isMap(type)) return `MAP(${typeName(type.keyType)}, ${typeName(type.valueType)})`;
  if (DataType.isStruct(type) || DataType.isUnion(type)) {
    const members = type.children.map(
      (inner) => `${quoteName(inner.name)} ${typeName(inner.type)}`,
    );
    return `${DataType.isStruct(type) ? "STRUCT" : "UNION"}(${members.join(", ")})`;
  }
  return "UNKNOWN";
}

const quoteName = (name: string): string =>
  /^[a-z_][a-z0-9_]*$/.test(name) ? name : `"${name.replaceAll('"', '""')}"`;

const INT64_MAX = 9_223_372_036_854_775_807n;
/** Each time unit: how many make a second, the digits of a fraction of a second, its TIMESTAMP. */
const UNITS = {
  [TimeUnit.SECOND]: { per: 1n, digits: 0, timestamp: "TIMESTAMP_S" },
  [TimeUnit.MILLISECOND]: { per: 1_000n, digits: 3, timestamp: "TIMESTAMP_MS" },
  [TimeUnit.MICROSECOND]: { per: 1_000_000n, digits: 6, timestamp: "TIMESTAMP" },
  [TimeUnit.NANOSECOND]: { per: 1_000_000_000n, digits: 9, timestamp: "TIMESTAMP_NS" },
} as const;

/** An integer of `unit`s since midnight as `HH:MM:SS[.fraction]`, trailing zeros dropped. */
function clock(ticks: bigint, unit: TimeUnit): string {
  const { per, digits } = UNITS[unit];
  const seconds = ticks / per;
  const pad = (n: bigint): string => String(n).padStart(2, "0");
  const fraction = String(ticks % per)
    .padStart(digits, "0")
    .replace(/0+$/, "");
  return `${pad(seconds / 3600n)}:${pad((seconds / 60n) % 60n)}:${pad(seconds % 60n)}${fraction ? `.${fraction}` : ""}`;
}

/**
 * A day number since 1970-01-01 as an ISO 8601 date, years past 9999 or before 0 expanded
 * (`+294247-01-10`). Computed in integers (Howard Hinnant's civil_from_days), not through a JS
 * Date, which holds only ±100,000,000 days where DuckDB's dates and timestamps reach further.
 */
function isoDate(days: number): string {
  // DuckDB's infinite dates arrive as the extremes of a 32-bit day number.
  if (days === 2_147_483_647) return "infinity";
  if (days === -2_147_483_647) return "-infinity";
  const shifted = days + 719_468;
  const era = Math.floor(shifted / 146_097);
  const dayOfEra = shifted - era * 146_097;
  const yearOfEra = Math.floor(
    (dayOfEra -
      Math.floor(dayOfEra / 1460) +
      Math.floor(dayOfEra / 36_524) -
      Math.floor(dayOfEra / 146_096)) /
      365,
  );
  const dayOfYear =
    dayOfEra - (365 * yearOfEra + Math.floor(yearOfEra / 4) - Math.floor(yearOfEra / 100));
  const fromMarch = Math.floor((5 * dayOfYear + 2) / 153);
  const day = dayOfYear - Math.floor((153 * fromMarch + 2) / 5) + 1;
  const month = fromMarch < 10 ? fromMarch + 3 : fromMarch - 9;
  const year = yearOfEra + era * 400 + (month <= 2 ? 1 : 0);
  const y =
    year >= 0 && year <= 9999
      ? String(year).padStart(4, "0")
      : `${year < 0 ? "-" : "+"}${String(Math.abs(year)).padStart(6, "0")}`;
  return `${y}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

/** A 128-bit two's-complement integer from four little-endian 32-bit words. */
function int128(words: Uint32Array, at: number): bigint {
  let value = 0n;
  for (let word = 3; word >= 0; word--) value = (value << 32n) | BigInt(words[at + word] ?? 0);
  return value >= 1n << 127n ? value - (1n << 128n) : value;
}

/**
 * How to read row `i` of `data` as a Value: decided once per column, so a page costs one closure
 * call per cell. Buffers enter as `unknown` and are narrowed: Arrow types them `any`. Exactness
 * comes from the raw buffers where Arrow's own getters round (timestamps, decimals, intervals).
 * Arrow slices a Data's value, offset and type-id buffers with it, so they are indexed by row as
 * they stand; only the validity bitmap keeps the slice's `offset`, and `getValid` applies it.
 */
function reader(data: Data): (i: number) => Value {
  const { type } = data;
  const values: unknown = data.values;
  const children = data.children.map((child) => reader(child));
  const vector = makeVector(data);
  const read = ((): ((i: number) => Value) => {
    if (DataType.isNull(type)) return () => null;
    if (DataType.isDecimal(type) && values instanceof Uint32Array) {
      const { scale } = type;
      return (i) => {
        const unscaled = int128(values, i * 4);
        if (scale === 0) return unscaled;
        const digits = String(unscaled < 0n ? -unscaled : unscaled).padStart(scale + 1, "0");
        return `${unscaled < 0n ? "-" : ""}${digits.slice(0, -scale)}.${digits.slice(-scale)}`;
      };
    }
    if (DataType.isDate(type) && values instanceof Int32Array) {
      return (i) => isoDate(values[i] ?? 0);
    }
    if (DataType.isTimestamp(type) && values instanceof BigInt64Array) {
      const { per } = UNITS[type.unit];
      return (i) => {
        const ticks = values[i] ?? 0n;
        // DuckDB's infinite timestamps are the extremes of a 64-bit count, in every unit.
        if (ticks === INT64_MAX) return "infinity";
        if (ticks === -INT64_MAX) return "-infinity";
        const day =
          ticks >= 0n
            ? ticks / (per * 86_400n)
            : -((-ticks + per * 86_400n - 1n) / (per * 86_400n));
        return `${isoDate(Number(day))}T${clock(ticks - day * per * 86_400n, type.unit)}Z`;
      };
    }
    if (
      DataType.isTime(type) &&
      (values instanceof BigInt64Array || values instanceof Int32Array)
    ) {
      return (i) => clock(BigInt(values[i] ?? 0), type.unit);
    }
    if (DataType.isInterval(type) && values instanceof Int32Array) {
      return (i) => {
        const at = i * 4;
        const months = values[at] ?? 0;
        const days = values[at + 1] ?? 0;
        const nanos = (BigInt(values[at + 3] ?? 0) << 32n) | BigInt((values[at + 2] ?? 0) >>> 0);
        const parts: string[] = [];
        const years = Math.trunc(months / 12);
        const plural = (n: number, unit: string): string =>
          `${String(n)} ${unit}${Math.abs(n) === 1 ? "" : "s"}`;
        if (years !== 0) parts.push(plural(years, "year"));
        if (months % 12 !== 0) parts.push(plural(months % 12, "month"));
        if (days !== 0) parts.push(plural(days, "day"));
        if (nanos !== 0n || parts.length === 0) {
          parts.push(
            `${nanos < 0n ? "-" : ""}${clock((nanos < 0n ? -nanos : nanos) / 1000n, TimeUnit.MICROSECOND)}`,
          );
        }
        return parts.join(" ");
      };
    }
    if (DataType.isList(type) || DataType.isMap(type)) {
      const offsets: unknown = data.valueOffsets;
      const items = children[0];
      if (!(offsets instanceof Int32Array) || items === undefined) throw unread(type);
      if (DataType.isMap(type)) {
        // A map's entries are a struct of key and value; read each entry as a [key, value] pair.
        const entries = data.children[0]?.children.map((child) => reader(child)) ?? [];
        return (i) => {
          const pairs: Value[] = [];
          for (let j = offsets[i] ?? 0; j < (offsets[i + 1] ?? 0); j++) {
            pairs.push(entries.map((entry) => entry(j)));
          }
          return pairs;
        };
      }
      return (i) => {
        const list: Value[] = [];
        for (let j = offsets[i] ?? 0; j < (offsets[i + 1] ?? 0); j++) list.push(items(j));
        return list;
      };
    }
    if (DataType.isFixedSizeList(type)) {
      const items = children[0];
      const size = type.listSize;
      if (items === undefined) throw unread(type);
      return (i) => Array.from({ length: size }, (_, j) => items(i * size + j));
    }
    if (DataType.isStruct(type)) {
      const fields = type.children.map((field, k) => {
        const child = children[k];
        if (child === undefined) throw unread(type);
        return [field.name, child] as const;
      });
      // Struct children are sliced with their parent, so they share its row numbers.
      return (i) => Object.fromEntries(fields.map(([name, child]) => [name, child(i)]));
    }
    if (DataType.isUnion(type)) {
      const ids: unknown = data.typeIds;
      const offsets: unknown = data.valueOffsets;
      if (!(ids instanceof Int8Array)) throw unread(type);
      return (i) => {
        const member = children[type.typeIdToChildIndex[ids[i] ?? -1] ?? -1];
        if (member === undefined) throw unread(type);
        const at =
          type.mode === UnionMode.Dense && offsets instanceof Int32Array ? (offsets[i] ?? 0) : i;
        return member(at);
      };
    }
    return (i) => {
      const value: unknown = vector.get(i);
      if (
        value === null ||
        typeof value === "boolean" ||
        typeof value === "number" ||
        typeof value === "bigint" ||
        typeof value === "string"
      ) {
        return value;
      }
      // A view's bytes would carry its whole buffer through structured clone: copy them out.
      if (value instanceof Uint8Array) return value.slice();
      throw unread(type);
    };
  })();
  // A union has no validity of its own: its members say whether a row is null.
  return DataType.isUnion(type) ? read : (i) => (data.getValid(i) ? read(i) : null);
}

/** An Arrow layout this reader does not know: a failure, never an invented value. */
const unread = (type: DataType): Error =>
  new Error(
    `DuckDB returned Arrow type ${String(type.typeId)} in a layout the data layer does not read`,
  );

/** duckdb-wasm's token type for a comment (its TokenType enum, which lives in each build). */
const COMMENT = 5;

/**
 * The COPY that `save` runs. The query loses what ends it, trailing semicolons and comments, as
 * DuckDB's own tokenizer finds them (so a `;` or `--` inside a string is never taken for one),
 * and goes in parentheses on lines of its own. It is written to `path` in the format the name's
 * extension says, straight to the file: no temporary file DuckDB would have to name.
 */
export function copySql(db: DuckDBBindings, sql: string, path: string): string {
  // The tokenizer's offsets count UTF-8 bytes.
  const bytes = new TextEncoder().encode(sql);
  const { offsets, types } = db.tokenize(sql);
  let end = bytes.length;
  for (let i = offsets.length - 1; i >= 0; i--) {
    const start = offsets[i] ?? 0;
    const type: number = types[i] ?? COMMENT;
    if (type !== COMMENT && new TextDecoder().decode(bytes.slice(start, end)).trim() !== ";") break;
    end = start;
  }
  const query = new TextDecoder().decode(bytes.slice(0, end));
  const format = path.endsWith(".parquet") ? "parquet" : path.endsWith(".csv") ? "csv" : "json";
  return `COPY (\n${query}\n) TO '${path.replaceAll("'", "''")}' (FORMAT ${format}, USE_TMP_FILE false)`;
}

/** Run a COPY and return how many rows it wrote, which DuckDB answers it with. */
async function copied(
  db: DuckDBBindings,
  conn: number,
  copy: string,
  cancelled: () => boolean,
): Promise<number> {
  const counted = new Kept(memoryStore());
  await execute(db, conn, copy, counted.sink, cancelled);
  const [count] = counted.read(0, 1)[0] ?? [];
  if (typeof count !== "bigint") {
    throw new Error(`COPY did not say how many rows it wrote (it gave ${typeof count})`);
  }
  return Number(count);
}

let tables = 0;

/**
 * Write to `path` what a `save` names: one query run straight into the file, or a kept result's
 * rows without running its query again. Those go into a table of this connection chunk by chunk,
 * which COPY writes out and which is then dropped; the table is in DuckDB's memory, so a result
 * bigger than that fails with DuckDB's own Out of Memory error, and running the SQL into the file
 * instead is the way round it. Answers how many rows the file holds.
 */
export async function save(
  db: DuckDBBindings,
  conn: number,
  from: string | Kept,
  path: string,
  cancelled: () => boolean,
): Promise<number> {
  if (typeof from === "string") return copied(db, conn, copySql(db, from, path), cancelled);
  const streams = await from.ended();
  const table = `dd_save_${String(++tables)}`;
  try {
    let create = true;
    for (const stream of streams) {
      if (cancelled()) throw new Failed("cancelled", "cancelled while its rows were being saved");
      duck(() => {
        db.insertArrowFromIPCStream(conn, stream, { name: table, create });
      });
      create = false;
      await yieldToLoop();
    }
    return await copied(db, conn, copySql(db, `from ${table}`, path), cancelled);
  } finally {
    db.runQuery(conn, `drop table if exists ${table}`);
  }
}
