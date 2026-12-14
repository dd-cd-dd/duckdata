// The contract between the page and the data worker (src/data/worker/), the wire form of
// everything DuckDB returns, and where saved files live. Both sides parse what they receive with
// these schemas, so nothing on either side is cast. No DOM or worker globals here: the page, the
// worker and the Node tests all import it. README.md, "The data layer", says why each message is shaped as it is.

import { z } from "zod";

/**
 * A DuckDB value as it crosses to the page: exact, and something structured clone carries.
 *
 * | DuckDB                                              | Value                                          |
 * | --------------------------------------------------- | ---------------------------------------------- |
 * | NULL (at any depth)                                 | `null`                                         |
 * | BOOLEAN                                             | `boolean`                                      |
 * | TINYINT … INTEGER, UTINYINT … UINTEGER, FLOAT, DOUBLE | `number` (NaN and ±Infinity included)        |
 * | BIGINT, UBIGINT, HUGEINT, DECIMAL(p, 0)             | `bigint`                                       |
 * | DECIMAL(p, s > 0)                                   | `string`, exact: `"-123.45"`                   |
 * | DATE                                                | `string`, ISO 8601: `"2024-02-29"`             |
 * | TIMESTAMP[_S/_MS/_NS], TIMESTAMPTZ                  | `string`, ISO 8601 in UTC: `"2024-01-02T03:04:05.123456Z"` |
 * | TIME                                                | `string`: `"12:34:56.789"`                     |
 * | INTERVAL                                            | `string`: `"1 year 2 months 3 days 04:05:06.7"` |
 * | VARCHAR, UUID, JSON, ENUM                           | `string`                                       |
 * | BLOB, BIT, BIGNUM                                   | `Uint8Array`                                   |
 * | LIST, ARRAY                                         | `Value[]`                                      |
 * | STRUCT                                              | `{ [field]: Value }`                           |
 * | MAP                                                 | `[key, value][]`                               |
 * | UNION                                               | the value of its member                        |
 *
 * Timestamps end in `Z` whatever their type: the engine runs with `TimeZone = 'UTC'`, so a
 * TIMESTAMP's wall time is the UTC instant DuckDB itself computes for it (`epoch(ts)`), and
 * `new Date(value)` reads either kind the same. A column's `type` says which it was. What Arrow
 * cannot carry is in README.md ("Values").
 */
export type Value =
  | null
  | boolean
  | number
  | bigint
  | string
  | Uint8Array
  | readonly Value[]
  | Struct;

/** A STRUCT's fields. An interface, as a Record of Value would be a circular alias. */
export interface Struct {
  readonly [field: string]: Value;
}

export const Value: z.ZodType<Value> = z.lazy(() =>
  z.union([
    z.null(),
    z.boolean(),
    // z.number() refuses NaN and the infinities, which DOUBLE holds.
    z.custom<number>((value) => typeof value === "number"),
    z.bigint(),
    z.string(),
    z.instanceof(Uint8Array),
    z.array(Value).readonly(),
    z.record(z.string(), Value).readonly(),
  ]),
);

/** One row of a result, its values in column order. */
export const Row = z.array(Value).readonly();
export type Row = z.infer<typeof Row>;

/**
 * A column of a result: its name as DuckDB gave it (names may repeat) and its type, named as
 * DuckDB names it (`BIGINT`, `DECIMAL(18,2)`, `TIMESTAMP WITH TIME ZONE`, `STRUCT(a INTEGER)`),
 * read from the Arrow schema of the result.
 */
export const Column = z.object({ name: z.string(), type: z.string() });
export type Column = z.infer<typeof Column>;

/**
 * A saved file: one in the origin's private file system (OPFS) under `duckdata/files/`, shared by
 * every view of the conversation. A file whose name DuckDB can read (Parquet, CSV, JSON) is
 * readable from SQL by this name, `from 'name.parquet'`. One directory, no paths: a name is word
 * characters and `-`, then one extension. No length is set here: OPFS refuses a name too long for
 * it, as a `storage` failure in its own words.
 */
export const FileName = z
  .string()
  .regex(/^[\w-]+\.[A-Za-z0-9]+$/, "a file name is word characters or -, then .ext");

/**
 * The name a tool gives a file it saves on its own account (a result too long for an answer, an
 * SVG too long for one): `<kind>-<FNV-1a of what made it>.<ext>`, so the same call replaces its
 * own file rather than adding another to the conversation's storage.
 */
export const ownName = (
  kind: "result" | "chart",
  ext: "parquet" | "svg",
  ...made: readonly string[]
): string => {
  const text = made.join("\u0000");
  let hash = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) hash = Math.imul(hash ^ text.charCodeAt(i), 0x01000193);
  return `${kind}-${(hash >>> 0).toString(16).padStart(8, "0")}.${ext}`;
};

/**
 * A file `save` can write: a FileName whose extension is a format DuckDB writes, as COPY infers it
 * (.json is newline-delimited). One pattern, so the JSON Schema an agent reads has one.
 */
export const SaveName = z
  .string()
  .regex(
    /^[\w-]+\.(parquet|csv|json)$/,
    "a saved file's name is word characters or -, then .parquet, .csv or .json",
  );

export const FileInfo = z.object({
  name: FileName,
  bytes: z.int().nonnegative(),
  /** When it was last written, in milliseconds since the epoch. */
  modified: z.int().nonnegative(),
});
export type FileInfo = z.infer<typeof FileInfo>;

/**
 * Where the data layer keeps things in OPFS, and the Web Locks that order them across every
 * worker and page of the origin (README.md, "Files, OPFS and several views").
 */
export const OPFS = {
  /** `duckdata/files/<name>`: saved files. `duckdata/workers/<id>/`: a live worker's scratch. */
  home: "duckdata",
  files: "files",
  workers: "workers",
  /** Held by a worker for its life; a worker whose lock is gone has its scratch removed. */
  workerLock: "duckdata/worker/",
  /** Held while a file is saved, written or deleted: one change at a time per name. */
  fileLock: "duckdata/file/",
} as const;

const Id = z.int().nonnegative();
/** DuckDB SQL: any statements, never blank. Tools take the agent's SQL with this schema too. */
export const Sql = z.string().trim().min(1, "the SQL is empty");

/**
 * What a tool's `sql` takes: SQL, or a saved file's bare name (`result-ab12.parquet`), which reads
 * all of it (`from 'result-ab12.parquet'`). A FileName is never SQL duckdb-wasm runs (it is a
 * Parser Error, measured), so the two cannot be mistaken for each other.
 */
export const SqlOrFile = Sql.transform((text) =>
  FileName.safeParse(text).success ? `from '${text}'` : text,
);

/**
 * What the page asks of the worker. Every request is answered once, by a Reply with its id.
 *
 * - `start` boots DuckDB, loads its extensions from `site` and attaches `<site>lake/` read-only.
 *   Every other request waits for it, so the first one is sent at once and nothing is lost.
 * - `query` runs SQL (any statements; the last one's result is kept). It is answered with the
 *   columns as soon as DuckDB has them, while its rows go on being stored, every one, in OPFS.
 * - `read` is a page of a query's rows, `query` being that request's id. It waits until the
 *   page's rows are stored or the query has ended, so a page never comes back short while more
 *   are coming.
 * - `save` writes a saved file, in the format its name's extension names: either `from` is SQL,
 *   one query run into the file, or it is a `query`'s id, and that query's rows go into the file
 *   without running it again. Such a save takes the query over: it waits for the query's last
 *   row, the query is no longer read or dropped by its own id, and dropping the save stops both.
 * - `drop` stops a `query` or `save` that is waiting or running (it then fails `cancelled`) and
 *   frees a query's stored rows. Answered with whether there was anything to stop or free.
 */
export const Request = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("start"), site: z.url({ protocol: /^https?$/ }).endsWith("/") }),
  z.object({ kind: z.literal("query"), sql: Sql }),
  z.object({
    kind: z.literal("read"),
    query: Id,
    offset: z.int().nonnegative(),
    limit: z.int().positive(),
  }),
  z.object({ kind: z.literal("save"), from: z.union([Sql, Id]), name: SaveName }),
  z.object({ kind: z.literal("drop"), request: Id }),
]);
export type Request = z.infer<typeof Request>;
export type Kind = Request["kind"];
/** The request of one kind. */
export type RequestOf<K extends Kind> = Extract<Request, { kind: K }>;

export const ToWorker = z.object({ id: Id, request: Request });
export type ToWorker = z.infer<typeof ToWorker>;

/** A page of a query's rows. */
export const Page = z.object({
  rows: z.array(Row).readonly(),
  /** Rows stored so far: once `done`, every row the query returned. */
  stored: z.int().nonnegative(),
  /** Whether the query has finished, so that `stored` is its whole count. */
  done: z.boolean(),
});
export type Page = z.infer<typeof Page>;

/** What each request kind answers when it succeeds. */
export const Replies = {
  /** DuckDB's own version, `v2.0.0`. */
  start: z.object({ version: z.string() }),
  query: z.object({ columns: z.array(Column).readonly() }),
  read: Page,
  save: z.object({ file: FileInfo, rows: z.int().nonnegative() }),
  drop: z.boolean(),
} satisfies Record<Kind, z.ZodType>;
export type Replies = { [K in Kind]: z.infer<(typeof Replies)[K]> };
/** Replies, typed so that `Replies[kind]` for a generic kind is that kind's schema. */
export const ReplyOf: { readonly [K in Kind]: z.ZodType<Replies[K]> } = Replies;

/**
 * Why a request failed. `message` is the cause's own words: DuckDB's error verbatim (with its
 * `Binder Error:` prefix and caret lines), or the browser's.
 *
 * - `sql`: DuckDB refused or failed the statement; fix the SQL
 * - `cancelled`: it was dropped, or its signal fired
 * - `storage`: OPFS refused (full, unavailable, a saved file replaced while a query read it)
 * - `missing`: no such query or file
 * - `engine`: DuckDB could not start, or stopped working; the client starts a new worker next time
 * - `request`: the request itself is not one the layer takes (a file name it refuses, say)
 * - `internal`: the data layer itself failed (a bug, or a value it cannot read): not the SQL's fault
 */
export const Failure = z.object({
  kind: z.enum(["sql", "cancelled", "storage", "missing", "engine", "request", "internal"]),
  message: z.string(),
});
export type Failure = z.infer<typeof Failure>;

/** The worker's start-up, step by step, for a view to show while it waits. */
export const Step = z.enum(["engine", "extensions", "lake"]);
export type Step = z.infer<typeof Step>;

/**
 * What the worker sends: a reply to a request, the step start-up has reached, or DuckDB's own
 * estimate of how far a running `query` or `save` has got (at most four times a second).
 */
export const FromWorker = z.discriminatedUnion("kind", [
  z.discriminatedUnion("ok", [
    z.object({ kind: z.literal("reply"), id: Id, ok: z.literal(true), value: z.unknown() }),
    z.object({ kind: z.literal("reply"), id: Id, ok: z.literal(false), failure: Failure }),
  ]),
  z.object({ kind: z.literal("step"), step: Step }),
  z.object({ kind: z.literal("progress"), id: Id, percent: z.number().min(0).max(100) }),
]);
export type FromWorker = z.infer<typeof FromWorker>;

/** A LIST, ARRAY or MAP, rather than a STRUCT. */
export const isList = (value: Value): value is readonly Value[] => Array.isArray(value);

/**
 * A value as text, for an agent to read, as DuckDB 2.0 casts it to VARCHAR: its spelling where it
 * has one (NULL, nan, inf), bytes as `\xHH` where they are not printable ASCII, and a string inside
 * a list or struct bare unless it would be misread (empty, `null` in any case, space at an end, or
 * one of `'"()[]{},:=\`), when it is quoted with `\'` and `\\` escaped. So nested DECIMALs and
 * DATEs read unquoted, and a TIME or TIMESTAMP quoted, as DuckDB prints them. It does not know the
 * column's type, so a MAP reads as a list of pairs.
 */
export function valueText(value: Value, nested = false): string {
  if (value === null) return "NULL";
  if (typeof value === "string" || value instanceof Uint8Array) {
    const text =
      typeof value === "string"
        ? value
        : Array.from(value, (byte) =>
            byte >= 0x20 && byte < 0x7f && byte !== 0x5c
              ? String.fromCharCode(byte)
              : `\\x${byte.toString(16).toUpperCase().padStart(2, "0")}`,
          ).join("");
    return nested && /^$|^null$|^\s|\s$|['"()[\]{},:=\\]/i.test(text)
      ? `'${text.replaceAll("\\", "\\\\").replaceAll("'", "\\'")}'`
      : text;
  }
  if (typeof value === "number") {
    return Number.isNaN(value)
      ? "nan"
      : Number.isFinite(value)
        ? String(value)
        : value > 0
          ? "inf"
          : "-inf";
  }
  if (typeof value === "bigint" || typeof value === "boolean") return String(value);
  if (isList(value)) return `[${value.map((item) => valueText(item, true)).join(", ")}]`;
  return `{${Object.entries(value)
    .map(([field, item]) => `'${field}': ${valueText(item, true)}`)
    .join(", ")}}`;
}
