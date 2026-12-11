// The contract between the UI and the query worker: constants, the OPFS manifest schema, both
// directions of worker messages, and the cache key. valibot schemas are the source of truth and
// the types are inferred from them, so nothing that crosses postMessage or comes out of OPFS is
// trusted before it has been parsed.
//
// Shared code may only use APIs that both the dom and webworker libs provide: crypto.subtle,
// TextEncoder, TextDecoder, URL and JSON.

import * as v from "valibot";

// ---------------------------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------------------------

export const FORMAT_VERSION = 6 as const;
/**
 * DuckDB's memory_limit, in GB, set when the engine starts, with spilling turned off (MEMORY_SQL).
 * Results stream to OPFS, so this bounds the engine only, never the size of a stored result.
 */
export const MEMORY_LIMIT_GB = 2;
export const UI_POLL_MS = 100;
export const ENGINE_POLL_MS = 100;
export const HEARTBEAT_MS = 1000;
export const STALE_MS = 2000;
export const FORCE_STOP_AFTER_MS = 3000;
export const NO_REPLY_MS = 5000;
export const BOOT_STALL_MS = 20_000;
export const PAGE_ROWS = 1000;
/** Brotli size of duckdb-base.wasm on jsDelivr; display only. */
export const WASM_DOWNLOAD_APPROX = "≈7 MB";

// ---------------------------------------------------------------------------------------------
// Scalars
// ---------------------------------------------------------------------------------------------

/** A row count or byte count: a non-negative safe integer. */
const CountSchema = v.pipe(v.number(), v.safeInteger(), v.minValue(0));
/** A duration or an epoch time in milliseconds: finite and non-negative, fractions allowed. */
const MsSchema = v.pipe(v.number(), v.finite(), v.minValue(0));
/** Run ids and worker ids are crypto.randomUUID() values; they become OPFS file names. */
const RunIdSchema = v.pipe(v.string(), v.uuid());
/** The cache key: sha256Hex(keyInput(…)), 64 lowercase hex characters; an OPFS directory name. */
const KeySchema = v.pipe(v.string(), v.regex(/^[0-9a-f]{64}$/));

// ---------------------------------------------------------------------------------------------
// OPFS paths: /lake-console/v<FORMAT_VERSION>/queries/<key>/<runId>.{json,arrows}
// ---------------------------------------------------------------------------------------------

export const ROOT_DIR = "lake-console";
export const VERSION_DIR = `v${String(FORMAT_VERSION)}` as const;
const QUERIES_DIR = "queries";
/** Directory names from the OPFS root down to the directory that holds one directory per key. */
export const QUERIES_PATH = [ROOT_DIR, VERSION_DIR, QUERIES_DIR] as const;

export const workerLockName = (workerId: string): string => `lake-console-worker:${workerId}`;
export const manifestFileName = (runId: string): string => `${runId}.json`;
export const arrowsFileName = (runId: string): string => `${runId}.arrows`;

/** What a file inside a key directory is, from its name alone. */
export function runFile(
  name: string,
): { kind: "manifest"; runId: string } | { kind: "arrows"; runId: string } | { kind: "other" } {
  const match = /^([0-9a-f-]{36})\.(json|arrows)$/.exec(name);
  const runId = match?.[1];
  const ext = match?.[2];
  if (runId === undefined || ext === undefined || !v.is(RunIdSchema, runId)) {
    return { kind: "other" };
  }
  return ext === "json" ? { kind: "manifest", runId } : { kind: "arrows", runId };
}

// ---------------------------------------------------------------------------------------------
// Engine and run vocabulary
// ---------------------------------------------------------------------------------------------

const ENGINE_STAGES = [
  "loading-engine",
  "loading-extensions",
  "attaching-lake",
  "reading-catalog",
  "sweeping-cache",
] as const;
const EngineStageSchema = v.picklist(ENGINE_STAGES);
export type EngineStage = v.InferOutput<typeof EngineStageSchema>;

/** Where the engine failed: a boot stage, a query, a cache clear, or "worker" when it was idle. */
const FailedAtSchema = v.picklist([...ENGINE_STAGES, "worker", "running-query", "clearing-cache"]);
export type FailedAt = v.InferOutput<typeof FailedAtSchema>;

const CacheModeSchema = v.picklist(["use", "bypass"]);
export type CacheMode = v.InferOutput<typeof CacheModeSchema>;

const RejectReasonSchema = v.picklist([
  "not-ready",
  "busy",
  "clearing-cache",
  "empty-sql",
  "lake-changed",
]);
export type RejectReason = v.InferOutput<typeof RejectReasonSchema>;

// ---------------------------------------------------------------------------------------------
// Run manifest: QUERIES_PATH/<key>/<runId>.json
// ---------------------------------------------------------------------------------------------

/**
 * Everything about the engine and the lake that a cached result depends on. DuckLake numbers
 * snapshots from 0, so a lake rebuilt by the same pipeline repeats its snapshot ids with other
 * data: the snapshot's time (to the microsecond) and the catalog file's fingerprint tell them
 * apart.
 */
const LakeIdentitySchema = v.object({
  lakeUrl: v.string(),
  snapshotId: v.string(),
  snapshotTime: v.string(),
  /** catalogFingerprint(…) of <lakeUrl>catalog.duckdb, read when the engine attached. */
  catalogFingerprint: v.string(),
  duckdbVersion: v.string(),
  duckdbSourceId: v.string(),
  wasmPackage: v.string(),
});
export type LakeIdentity = v.InferOutput<typeof LakeIdentitySchema>;

/**
 * Why a run failed. `message` is always verbatim, so DuckDB's LINE n and caret line up.
 * "storage-full": browser storage refused a write (QuotaExceededError); "storage": any other
 * browser storage failure; "removed": another tab deleted the stored result, which only the UI
 * sees, and which needs no message.
 */
const RunErrorSchema = v.variant("kind", [
  v.object({ kind: v.literal("engine"), message: v.string() }),
  v.object({ kind: v.literal("storage-full"), message: v.string() }),
  v.object({ kind: v.literal("storage"), message: v.string() }),
  v.object({ kind: v.literal("removed") }),
  v.object({ kind: v.literal("internal"), message: v.string() }),
]);
export type RunError = v.InferOutput<typeof RunErrorSchema>;

const CacheabilitySchema = v.variant("kind", [
  v.object({ kind: v.literal("cacheable") }),
  /**
   * A SELECT whose result can change between runs, so it is not cached, and the cache stays on.
   * volatile: functions whose result changes between runs, e.g. ["now", "random"]; outsideLake:
   * table functions that may read data outside the lake snapshot, e.g. ["read_csv"]. At least one
   * of the two is non-empty.
   */
  v.object({
    kind: v.literal("uncacheable-select"),
    volatile: v.array(v.string()),
    outsideLake: v.array(v.string()),
  }),
  /**
   * EXPLAIN [ANALYZE] of a SELECT: a plan (with timings for ANALYZE), never cached; it cannot change
   * session state, so the cache stays on.
   */
  v.object({ kind: v.literal("explain") }),
  /** DDL, DML, SET, …: not cached, and turns this engine's cache off. */
  v.object({ kind: v.literal("not-select") }),
  /** This engine's cache was already off. */
  v.object({ kind: v.literal("cache-off") }),
]);
export type Cacheability = v.InferOutput<typeof CacheabilitySchema>;

const RunBaseEntries = {
  formatVersion: v.literal(FORMAT_VERSION),
  key: KeySchema,
  runId: RunIdSchema,
  workerId: RunIdSchema,
  sqlNormalized: v.string(),
  lake: LakeIdentitySchema,
  cacheability: CacheabilitySchema,
  submittedAt: MsSchema,
  startedAt: MsSchema,
  heartbeatAt: MsSchema,
};

/**
 * What a run is doing. DuckDB streams: most of its work happens while rows are fetched, so the
 * phases say what can be seen, not where the time goes. "waiting": no rows yet (DuckDB is
 * planning, scanning, or computing a blocking result); "streaming": rows are being written to
 * browser storage while DuckDB keeps producing them.
 */
const PhaseSchema = v.picklist(["waiting", "streaming"]);
export type Phase = v.InferOutput<typeof PhaseSchema>;

/**
 * navigator.storage.estimate(), taken when a run failed because browser storage was full, so the
 * failure can say how much this site may store; "not-measured" for every other run.
 */
const QuotaSchema = v.variant("kind", [
  v.object({ kind: v.literal("not-measured") }),
  v.object({ kind: v.literal("measured"), quotaBytes: CountSchema, usageBytes: CountSchema }),
]);
export type Quota = v.InferOutput<typeof QuotaSchema>;

export const RunManifestSchema = v.variant("state", [
  v.object({
    ...RunBaseEntries,
    state: v.literal("running"),
    phase: PhaseSchema,
    rowsStored: CountSchema,
    bytesStored: CountSchema,
  }),
  v.object({
    ...RunBaseEntries,
    state: v.literal("done"),
    finishedAt: MsSchema,
    /** From the start of the run to its end, and to its first rows (= totalMs with no rows). */
    totalMs: MsSchema,
    firstRowsMs: MsSchema,
    rowsStored: CountSchema,
    bytesStored: CountSchema,
  }),
  v.object({
    ...RunBaseEntries,
    state: v.literal("failed"),
    finishedAt: MsSchema,
    phase: PhaseSchema,
    error: RunErrorSchema,
    /** How far storing got before the failure. */
    rowsStored: CountSchema,
    bytesStored: CountSchema,
    quota: QuotaSchema,
  }),
  v.object({
    ...RunBaseEntries,
    state: v.literal("cancelled"),
    finishedAt: MsSchema,
    phase: PhaseSchema,
    /** How far storing got before the cancel; the rows are not kept. */
    rowsStored: CountSchema,
    bytesStored: CountSchema,
  }),
]);
export type RunManifest = v.InferOutput<typeof RunManifestSchema>;
export type RunningManifest = Extract<RunManifest, { state: "running" }>;
export type DoneManifest = Extract<RunManifest, { state: "done" }>;
export type FailedManifest = Extract<RunManifest, { state: "failed" }>;
export type CancelledManifest = Extract<RunManifest, { state: "cancelled" }>;

// ---------------------------------------------------------------------------------------------
// Catalog and cache
// ---------------------------------------------------------------------------------------------

/** `path` is the node's names below the `lake` database, ending with its own name. */
export type CatalogNode =
  | { kind: "schema"; name: string; path: string[]; children: CatalogNode[] }
  | {
      kind: "table";
      name: string;
      path: string[];
      estimatedRows: string;
      columns: { name: string; type: string; nullable: boolean }[];
    };

const CatalogNodeSchema: v.GenericSchema<CatalogNode> = v.lazy(() =>
  v.variant("kind", [
    v.object({
      kind: v.literal("schema"),
      name: v.string(),
      path: v.array(v.string()),
      children: v.array(CatalogNodeSchema),
    }),
    v.object({
      kind: v.literal("table"),
      name: v.string(),
      path: v.array(v.string()),
      estimatedRows: v.string(),
      columns: v.array(v.object({ name: v.string(), type: v.string(), nullable: v.boolean() })),
    }),
  ]),
);

/** Reusable runs only: done + cacheable + the .arrows size matches bytesStored. */
const CacheStatsSchema = v.object({
  reusableRuns: CountSchema,
  reusableBytes: CountSchema,
  asOf: MsSchema,
});
export type CacheStats = v.InferOutput<typeof CacheStatsSchema>;

const ClearedSchema = v.variant("kind", [
  v.object({ kind: v.literal("no") }),
  /**
   * cached*: reusable results removed; other*: every other result file removed (this worker's
   * last, uncached run, and leftovers of dead workers); skippedInUse: other live workers' runs.
   */
  v.object({
    kind: v.literal("yes"),
    cachedRuns: CountSchema,
    cachedBytes: CountSchema,
    otherRuns: CountSchema,
    otherBytes: CountSchema,
    skippedInUse: CountSchema,
  }),
]);
export type Cleared = v.InferOutput<typeof ClearedSchema>;

/**
 * Which statement turned an engine's cache off: its first line of code, or, when no single
 * statement of the text could be named, how many statements the text had.
 */
const CacheOffCauseSchema = v.variant("kind", [
  v.object({ kind: v.literal("statement"), firstLine: v.string() }),
  v.object({ kind: v.literal("one-of"), statements: CountSchema }),
]);
export type CacheOffCause = v.InferOutput<typeof CacheOffCauseSchema>;

// ---------------------------------------------------------------------------------------------
// Worker messages. Both onmessage handlers take MessageEvent<unknown> and parse with these.
// ---------------------------------------------------------------------------------------------

export const ToWorkerSchema = v.variant("type", [
  v.object({ type: v.literal("start"), lakeUrl: v.string() }),
  v.object({
    type: v.literal("submit"),
    runId: RunIdSchema,
    sql: v.string(),
    cache: CacheModeSchema,
  }),
  v.object({ type: v.literal("cancel"), runId: RunIdSchema }),
  v.object({ type: v.literal("clear-cache") }),
]);
export type ToWorker = v.InferOutput<typeof ToWorkerSchema>;

export const FromWorkerSchema = v.variant("type", [
  v.object({ type: v.literal("engine"), stage: EngineStageSchema, at: MsSchema }),
  /** Throttled to 4/s; may never arrive. */
  v.object({ type: v.literal("engine-progress"), unpackedBytes: CountSchema }),
  v.object({
    type: v.literal("ready"),
    lake: LakeIdentitySchema,
    catalog: v.array(CatalogNodeSchema),
    keywords: v.array(v.string()),
    quoteWords: v.array(v.string()),
    cache: CacheStatsSchema,
    bootMs: MsSchema,
  }),
  /** `error` is errorText(e), verbatim. */
  v.object({ type: v.literal("engine-failed"), at: FailedAtSchema, error: v.string() }),
  v.object({ type: v.literal("lake-changed") }),
  v.object({
    type: v.literal("cache-off"),
    becauseRunId: RunIdSchema,
    cause: CacheOffCauseSchema,
  }),
  v.object({
    type: v.literal("accepted"),
    requestedRunId: RunIdSchema,
    key: KeySchema,
    manifestRunId: RunIdSchema,
    source: v.picklist(["fresh", "cache"]),
  }),
  v.object({
    type: v.literal("rejected"),
    requestedRunId: RunIdSchema,
    reason: RejectReasonSchema,
  }),
  /** The run failed before any manifest existed. */
  v.object({ type: v.literal("run-failed"), requestedRunId: RunIdSchema, error: RunErrorSchema }),
  v.object({ type: v.literal("cache"), stats: CacheStatsSchema, cleared: ClearedSchema }),
]);
export type FromWorker = v.InferOutput<typeof FromWorkerSchema>;

// ---------------------------------------------------------------------------------------------
// Cache key and error text
// ---------------------------------------------------------------------------------------------

/**
 * CRLF/CR → LF, trim, then strip trailing semicolons and whitespace. Inner whitespace and case are
 * left alone: normalising inside the text could make string literals collide, and a different
 * spelling only costs a cache miss. The worker executes the raw editor text, not this.
 */
export function normalizeSql(sql: string): string {
  const text = sql.replace(/\r\n?/g, "\n").trim();
  // A loop rather than /[\s;]+$/, which backtracks quadratically over long inner runs of blanks.
  let end = text.length;
  while (end > 0 && /[\s;]/.test(text.charAt(end - 1))) {
    end -= 1;
  }
  return text.slice(0, end);
}

/** The text the cache key hashes: every input that can change a stored result. */
export function keyInput(lake: LakeIdentity, sql: string): string {
  return JSON.stringify([
    FORMAT_VERSION,
    lake.wasmPackage,
    lake.duckdbVersion,
    lake.duckdbSourceId,
    lake.lakeUrl,
    lake.snapshotId,
    lake.snapshotTime,
    lake.catalogFingerprint,
    normalizeSql(sql),
  ]);
}

/** SHA-256 of the bytes, or of the text as UTF-8, as 64 lowercase hex characters. */
export async function sha256Hex(data: string | Uint8Array<ArrayBuffer>): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    typeof data === "string" ? new TextEncoder().encode(data) : data,
  );
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

// ---------------------------------------------------------------------------------------------
// Which lake, and which publish of it
// ---------------------------------------------------------------------------------------------

/**
 * The lake URL a page starts its engine on: `?lake=` when the page's URL has one, else the URL the
 * build was given (`built`, VITE_LAKE_URL: production's console is not served beside its lake),
 * else, with `built` empty, the page's own directory, where dev and the tests serve the lake.
 * Nothing is validated here: the worker does that, and its error says what is wrong.
 */
export function chooseLakeUrl(pageUrl: string, built: string): string {
  const page = new URL(pageUrl);
  return page.searchParams.get("lake") ?? (built === "" ? new URL("./", page).href : built);
}

/**
 * How much of catalog.duckdb the republish check reads: the three 4096-byte blocks every DuckDB
 * file starts with, its main header and its two database headers.
 */
export const CATALOG_HEAD_BYTES = 3 * 4096;

/**
 * What tells one publish of <lakeUrl>catalog.duckdb from the next: the SHA-256 of `head`, the
 * file's first CATALOG_HEAD_BYTES, then the ETag and Last-Modified of the response when the page
 * may read them ("" when it may not, or the server sends none).
 *
 * The bytes carry the check. DuckDB gives a database file a random 16-byte identifier, kept in
 * the main header, when it creates the file (measured with DuckDB 2.0.1: two files built by the
 * same steps differ there and nowhere else in the head), and every checkpoint writes a database
 * header with the next iteration count, so the head differs for every build of a catalog and
 * after every write to one. Response headers cannot do this from another origin: a script reads
 * only the headers CORS lets it, production's lake exposes no ETag (and must not: infra/main.tf),
 * Cloudflare Pages sends no Last-Modified, and Content-Length is a whole number of DuckDB blocks,
 * which a republish usually leaves the same. The validators stay in for a server that replaces
 * the file without changing its bytes: httpfs sends the ETag it read as If-Match, so its reads
 * fail from then on and the engine has to reattach.
 *
 * "not-duckdb" when `head` is not the start of a DuckDB file: too short, or no magic bytes.
 */
export async function catalogFingerprint(
  head: Uint8Array<ArrayBuffer>,
  etag: string,
  lastModified: string,
): Promise<{ kind: "fingerprint"; value: string } | { kind: "not-duckdb" }> {
  // The main header is an 8-byte checksum, then the magic bytes.
  return head.length === CATALOG_HEAD_BYTES &&
    new TextDecoder().decode(head.subarray(8, 12)) === "DUCK"
    ? { kind: "fingerprint", value: [await sha256Hex(head), etag, lastModified].join("|") }
    : { kind: "not-duckdb" };
}

/** An error as text, verbatim: the message, prefixed by the name unless it is plain "Error". */
export function errorText(e: unknown): string {
  return e instanceof Error
    ? e.name === "Error"
      ? e.message
      : `${e.name}: ${e.message}`
    : String(e);
}

const DuckDBErrorJsonSchema = v.object({
  exception_type: v.string(),
  exception_message: v.string(),
});

/**
 * A DuckDB error as text, verbatim. startPendingQuery reports parser errors as JSON,
 * {"exception_type":"Parser","exception_message":"syntax error …\n\nLINE 1: …"}, where conn.query
 * reports the same error as "Parser Error: syntax error …". The JSON form becomes that text form,
 * so every error reads the same and duckdbErrorPrefix finds its class. Anything else is
 * errorText(e), unchanged.
 */
export function duckdbErrorText(e: unknown): string {
  const text = errorText(e);
  if (!text.startsWith("{")) {
    return text;
  }
  const raw = ((): unknown => {
    try {
      return JSON.parse(text);
    } catch {
      return text;
    }
  })();
  const parsed = v.safeParse(DuckDBErrorJsonSchema, raw);
  return parsed.success
    ? `${parsed.output.exception_type} Error: ${parsed.output.exception_message}`
    : text;
}

/** DuckDB's error class at the start of a message, e.g. "Catalog Error", "IO Error". */
export function duckdbErrorPrefix(
  message: string,
): { kind: "prefix"; prefix: string } | { kind: "none" } {
  const prefix = /^([A-Z][A-Za-z]*(?: [A-Z][A-Za-z]*)* Error):/.exec(message)?.[1];
  return prefix === undefined ? { kind: "none" } : { kind: "prefix", prefix };
}
