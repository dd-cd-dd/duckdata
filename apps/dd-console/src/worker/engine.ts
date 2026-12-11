// The query worker. It runs the duckdb-wasm blocking build in this module worker, attaches the
// published lake over HTTP (from the page's own origin in dev, from another origin in production),
// and streams each run's raw Arrow IPC chunks straight into OPFS:
//
//   QUERIES_PATH/<key>/<runId>.json    RunManifest, replaced atomically on every write
//   QUERIES_PATH/<key>/<runId>.arrows  schema message + record batches + EOS
//
// Every chunk of a result is stored: there is no row or size cap, and the only storage stop is a
// real quota error. DuckDB runs with memory_limit MEMORY_LIMIT_GB and no spilling (MEMORY_SQL),
// which bounds the engine, not the result. The UI never receives result data by message. It polls the manifest and, once the
// manifest says done, streams one page of rows at a time out of the .arrows file. Only this
// worker writes to OPFS. Each worker holds the Web Lock lake-console-worker:<workerId> for its
// whole life, so housekeeping in any tab can tell a live worker's runs from a dead worker's
// leftovers.

import {
  List,
  MessageReader,
  Vector,
  type Bool,
  type Int32,
  type Table,
  type TypeMap,
  type Utf8,
} from "apache-arrow";
import {
  BROWSER_RUNTIME,
  createDuckDB,
  PACKAGE_VERSION,
  VoidLogger,
  type DuckDBBindings,
  type DuckDBConnection,
} from "duckdb-blocking";
import * as v from "valibot";
import {
  arrowsFileName,
  CATALOG_HEAD_BYTES,
  catalogFingerprint,
  type Cacheability,
  type CacheOffCause,
  type CacheMode,
  type CacheStats,
  type Cleared,
  type DoneManifest,
  duckdbErrorPrefix,
  duckdbErrorText,
  ENGINE_POLL_MS,
  type EngineStage,
  errorText,
  type FailedAt,
  FORMAT_VERSION,
  type FromWorker,
  HEARTBEAT_MS,
  keyInput,
  type LakeIdentity,
  manifestFileName,
  type Phase,
  type Quota,
  normalizeSql,
  QUERIES_PATH,
  ROOT_DIR,
  type RunError,
  runFile,
  type RunManifest,
  RunManifestSchema,
  type RunningManifest,
  sha256Hex,
  STALE_MS,
  ToWorkerSchema,
  VERSION_DIR,
  workerLockName,
} from "../shared/protocol";
import {
  attachSql,
  buildCatalog,
  classifySql,
  COLUMNS_SQL,
  explainedStatement,
  EXTENSIONS,
  firstCodeLine,
  KEYWORDS_SQL,
  MEMORY_SQL,
  QUOTE_CATEGORIES,
  SCHEMAS_SQL,
  SNAPSHOT_SQL,
  splitStatements,
  TIMEZONE_SQL,
  VERSION_SQL,
  type ColumnRow,
  type SchemaRow,
} from "../shared/sql";

// ---------------------------------------------------------------------------------------------
// If-Match fix (duckdb-wasm#2306)
// ---------------------------------------------------------------------------------------------
//
// httpfs sends `If-Match: <etag>` on its range reads of catalog.duckdb, but the wasm runtime passes
// every header value except Authorization through encodeURI before XMLHttpRequest.setRequestHeader,
// so the server receives `If-Match: %22…%22`. A server that enforces If-Match (nginx, Caddy, S3,
// R2) answers 412 and ATTACH fails with "ETag on reading file … changed after it was opened". The
// blocking build has the same code as the async one. Lenient servers, including Vite's dev server
// (sirv only looks at If-None-Match), ignore the header, which hides the bug.
//
// The runtime looks XMLHttpRequest up on the global object for every request, so this worker
// replaces it with a subclass that undoes the encoding on If-Match only, and only when the value is
// exactly what encodeURI produces, so a runtime that stops encoding (upstream PR #2297) passes
// through unchanged. Fixing it here, rather than stripping ETag on the server, keeps httpfs's ETag
// check working on every host that lets the page read the ETag.
//
// httpfs sends If-Match only when it could read an ETag. Same-origin it always can. From another
// origin it can only when the lake lists ETag in Access-Control-Expose-Headers, and If-Match is
// then a header the browser preflights, so that lake must also answer OPTIONS and allow it.
// Production's lake (https://lake.mallard.fish/, read from https://console.mallard.fish/) exposes
// no ETag on purpose (infra/main.tf): httpfs sends no If-Match there, this fix does nothing, no
// request is preflighted, and nothing in httpfs notices a catalog replaced under it. That is the
// republish check's job (readCatalogFingerprint below).
// tests/unit/engine.test.ts fails when the bundled runtime stops encoding header values, and
// tests/e2e/engine.spec.ts attaches through a server that answers 412 to a wrong If-Match.

class IfMatchDecodingXMLHttpRequest extends XMLHttpRequest {
  override setRequestHeader(name: string, value: string): void {
    super.setRequestHeader(name, name.toLowerCase() === "if-match" ? undoEncodeUri(value) : value);
  }
}

function undoEncodeUri(value: string): string {
  try {
    const decoded = decodeURI(value);
    return encodeURI(decoded) === value ? decoded : value;
  } catch {
    return value;
  }
}

self.XMLHttpRequest = IfMatchDecodingXMLHttpRequest;

// ---------------------------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------------------------

interface Ready {
  s: "ready";
  bindings: DuckDBBindings;
  connId: number;
  conn: DuckDBConnection;
  lake: LakeIdentity;
  cache: { kind: "on" } | { kind: "off" };
  /** /lake-console */
  root: FileSystemDirectoryHandle;
  /** QUERIES_PATH */
  queries: FileSystemDirectoryHandle;
}

type Engine = { s: "new" } | { s: "booting" } | Ready | { s: "lake-changed" } | { s: "failed" };

interface ActiveRun {
  kind: "run";
  runId: string;
  cancelRequested: boolean;
}

let engine: Engine = { s: "new" };
/**
 * What the worker is doing now, for an engine-failed message from anywhere, including the global
 * error handlers: the boot stage while booting, then the query or the cache clear in progress,
 * and "worker" when it is idle.
 */
let doing: FailedAt = "worker";
let active: { kind: "none" } | ActiveRun | { kind: "clearing" } = { kind: "none" };
/** The last run this worker wrote; dropped at the next submit unless it is reusable. */
let previous:
  | { kind: "none" }
  | { kind: "run"; keyDir: FileSystemDirectoryHandle; runId: string; keep: boolean } = {
  kind: "none",
};
const workerId = crypto.randomUUID();
/** `engine` as it is now; TypeScript keeps a narrowed `engine` across awaits, which is wrong. */
const currentEngine = (): Engine => engine;

const post = (msg: FromWorker): void => {
  postMessage(msg);
};

/** Let queued messages (cancel, clear-cache) run between engine polls. */
const yieldToLoop = (): Promise<void> =>
  new Promise((resolve) => {
    const channel = new MessageChannel();
    channel.port1.onmessage = () => {
      channel.port1.close();
      resolve();
    };
    channel.port2.postMessage(0);
  });

// ---------------------------------------------------------------------------------------------
// Errors
// ---------------------------------------------------------------------------------------------

/** Something a b.* call into DuckDB threw. The message is DuckDB's, verbatim. */
class DuckDBCallError extends Error {
  readonly original: unknown;
  constructor(original: unknown) {
    super(duckdbErrorText(original));
    this.name = "DuckDBCallError";
    this.original = original;
  }
}

function duck<R>(call: () => R): R {
  try {
    return call();
  } catch (e) {
    throw new DuckDBCallError(e);
  }
}

/** The WebAssembly trap behind an error, if there is one: the engine is then unusable. */
function crashOf(e: unknown): { kind: "crash"; text: string } | { kind: "none" } {
  const original = e instanceof DuckDBCallError ? e.original : e;
  return original instanceof WebAssembly.RuntimeError
    ? { kind: "crash", text: errorText(original) }
    : { kind: "none" };
}

const STORAGE_ERRORS = ["QuotaExceededError", "NoModificationAllowedError", "NotFoundError"];

/** Browser storage refused a write because this site's quota is used up. */
const storageFull = (e: unknown): boolean =>
  e instanceof DOMException && e.name === "QuotaExceededError";

function runError(e: unknown): RunError {
  const crash = crashOf(e);
  if (crash.kind === "crash") {
    return {
      kind: "internal",
      message: `DuckDB engine crashed (${crash.text}); the engine must be restarted`,
    };
  }
  if (e instanceof DuckDBCallError) {
    return { kind: "engine", message: e.message };
  }
  if (e instanceof DOMException && STORAGE_ERRORS.includes(e.name)) {
    return { kind: storageFull(e) ? "storage-full" : "storage", message: errorText(e) };
  }
  return { kind: "internal", message: errorText(e) };
}

/** The wasm the engine loads; it is named in a loading-engine failure. */
const WASM_URL = `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${PACKAGE_VERSION}/dist/duckdb-base.wasm`;

/**
 * Fail the engine and say so, once: the first failure is the cause, and a later one (the global
 * handlers often see the same error again) would only hide it. A loading-engine error names the
 * wasm URL, since the error itself (e.g. "Failed to fetch") does not.
 */
function engineFailed(at: FailedAt, error: string): void {
  if (engine.s === "failed") {
    return;
  }
  engine = { s: "failed" };
  post({
    type: "engine-failed",
    at,
    error: at === "loading-engine" ? `could not load ${WASM_URL}: ${error}` : error,
  });
}

/** Fail the engine if `e` is a WebAssembly trap. */
function failIfCrashed(e: unknown, at: FailedAt): void {
  const crash = crashOf(e);
  if (crash.kind === "crash") {
    engineFailed(at, crash.text);
  }
}

// ---------------------------------------------------------------------------------------------
// Typed reads of DuckDB results: every value enters as unknown and is narrowed here.
// ---------------------------------------------------------------------------------------------

type NoColumns = Record<string, never>;

function textAt<T extends TypeMap>(table: Table<T>, column: keyof T & string, row: number): string {
  const value: unknown = table.getChild(column)?.get(row);
  if (typeof value !== "string") {
    throw new Error(`expected text in ${column} row ${String(row)}, got ${String(value)}`);
  }
  return value;
}

function boolAt<T extends TypeMap>(
  table: Table<T>,
  column: keyof T & string,
  row: number,
): boolean {
  const value: unknown = table.getChild(column)?.get(row);
  if (typeof value !== "boolean") {
    throw new Error(`expected a boolean in ${column} row ${String(row)}, got ${String(value)}`);
  }
  return value;
}

/** A list of text at `column`, `row`, narrowed item by item; anything else is "other". */
function textList<T extends TypeMap>(
  table: Table<T>,
  column: keyof T & string,
  row: number,
): { kind: "list"; items: string[] } | { kind: "other"; seen: string } {
  const value: unknown = table.getChild(column)?.get(row);
  if (!(value instanceof Vector)) {
    return { kind: "other", seen: String(value) };
  }
  const items: string[] = [];
  for (const item of value) {
    const text: unknown = item;
    if (typeof text !== "string") {
      return { kind: "other", seen: `a list holding ${String(text)}` };
    }
    items.push(text);
  }
  return { kind: "list", items };
}

function textListAt<T extends TypeMap>(
  table: Table<T>,
  column: keyof T & string,
  row: number,
): string[] {
  const list = textList(table, column, row);
  if (list.kind === "other") {
    throw new Error(`expected a list of text in ${column} row ${String(row)}, got ${list.seen}`);
  }
  return list.items;
}

type Classified =
  | { kind: "empty"; seen: string }
  | {
      kind: "statements";
      cacheability: Exclude<Cacheability, { kind: "cache-off" }>;
      parse: "rejected" | "parsed";
      seen: string;
    };

/**
 * classifyText's verdict, except that one EXPLAIN [ANALYZE] of a SELECT, which json_serialize_sql
 * cannot serialize, is "explain": it changes no session state, so it must not turn the cache off.
 */
function classify(conn: DuckDBConnection, sql: string): Classified {
  const whole = classifyText(conn, sql);
  const explain = explainedStatement(sql);
  if (
    whole.kind === "statements" &&
    whole.cacheability.kind === "not-select" &&
    whole.parse === "parsed" &&
    explain.kind === "explain" &&
    splitStatements(sql).length === 1
  ) {
    const inner = classifyText(conn, explain.statement);
    if (inner.kind === "statements" && inner.cacheability.kind !== "not-select") {
      return { ...whole, cacheability: { kind: "explain" } };
    }
  }
  return whole;
}

/**
 * The first statement of `sql` that may change session state, named for the ENGINE line: each
 * statement (split as splitStatements does) is classified on its own until one is not a SELECT.
 * "one-of" when none is, which happens only when DuckDB splits the text differently, or when
 * classifying fails.
 */
function cacheOffCause(conn: DuckDBConnection, sql: string): CacheOffCause {
  const statements = splitStatements(sql);
  try {
    for (const statement of statements) {
      const verdict = classify(conn, statement);
      if (verdict.kind === "statements" && verdict.cacheability.kind === "not-select") {
        return { kind: "statement", firstLine: firstCodeLine(statement) };
      }
    }
  } catch {
    // A statement that cannot be classified is not named; the count still is.
  }
  return { kind: "one-of", statements: statements.length };
}

/**
 * classifySql's verdict, plus what came back, for the boot probe's error message. "empty" is text
 * that parses to no statement at all (only comments). `parse` is "rejected" only when DuckDB's
 * parser rejected the whole text, so running it runs nothing.
 */
function classifyText(conn: DuckDBConnection, sql: string): Classified {
  const table = conn.query<{
    e: Utf8;
    et: Utf8;
    n: Int32;
    volatile: List<Utf8>;
    outside: List<Utf8>;
  }>(classifySql(sql));
  const e: unknown = table.getChild("e")?.get(0);
  const et: unknown = table.getChild("et")?.get(0);
  const n: unknown = table.getChild("n")?.get(0);
  const volatile = textList(table, "volatile", 0);
  const outside = textList(table, "outside", 0);
  const parse = et === "parser" ? "rejected" : "parsed";
  const listText = (list: ReturnType<typeof textList>): string =>
    list.kind === "list" ? `[${list.items.join(", ")}]` : list.seen;
  const seen = `e=${String(e)}, et=${String(et)}, n=${String(n)}, volatile=${listText(volatile)}, outside=${listText(outside)}`;
  if (e === "false" && n === 0) {
    return { kind: "empty", seen };
  }
  if (e !== "false" || volatile.kind === "other" || outside.kind === "other") {
    return { kind: "statements", cacheability: { kind: "not-select" }, parse, seen };
  }
  return {
    kind: "statements",
    cacheability:
      volatile.items.length === 0 && outside.items.length === 0
        ? { kind: "cacheable" }
        : { kind: "uncacheable-select", volatile: volatile.items, outsideLake: outside.items },
    parse,
    seen,
  };
}

// ---------------------------------------------------------------------------------------------
// The catalog's fingerprint, for the republish check
// ---------------------------------------------------------------------------------------------

/**
 * catalogFingerprint of <lakeUrl>catalog.duckdb as it is served now: one ranged GET of the file's
 * head, never a HEAD, because the lake is usually on another origin and its headers alone cannot
 * tell two publishes apart there. A range of this form is CORS-safelisted, and `cache: "no-store"`
 * adds only headers the browser sets itself, so the request is not preflighted.
 */
async function readCatalogFingerprint(lakeUrl: string): Promise<string> {
  const response = await fetch(`${lakeUrl}catalog.duckdb`, {
    headers: { Range: `bytes=0-${String(CATALOG_HEAD_BYTES - 1)}` },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`HTTP ${String(response.status)} ${response.statusText}`.trimEnd());
  }
  // A dev server or SPA host answers a wrong path with its index.html and status 200; ATTACH would
  // then report a corrupt database file, not a wrong URL.
  if ((response.headers.get("content-type") ?? "").toLowerCase().startsWith("text/html")) {
    throw new Error("returned an HTML page, not a DuckDB file. Check the lake URL.");
  }
  // A server that ignores Range (*.pages.dev) sends the whole file: take the head, drop the rest.
  const head = new Uint8Array(CATALOG_HEAD_BYTES);
  let filled = 0;
  if (response.body !== null) {
    const reader = response.body.getReader();
    while (filled < head.length) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      const part = value.subarray(0, head.length - filled);
      head.set(part, filled);
      filled += part.length;
    }
    await reader.cancel();
  }
  const fingerprint = await catalogFingerprint(
    head.subarray(0, filled),
    response.headers.get("etag") ?? "",
    response.headers.get("last-modified") ?? "",
  );
  if (fingerprint.kind === "not-duckdb") {
    throw new Error(
      `returned ${String(filled)} bytes that are not the start of a DuckDB file. Check the lake URL.`,
    );
  }
  return fingerprint.value;
}

// ---------------------------------------------------------------------------------------------
// OPFS
// ---------------------------------------------------------------------------------------------

/** Remove an entry; another tab or a dying worker may have removed or locked it first. */
async function removeEntry(
  dir: FileSystemDirectoryHandle,
  name: string,
  recursive: boolean,
): Promise<void> {
  try {
    await dir.removeEntry(name, { recursive });
  } catch (e) {
    if (
      e instanceof DOMException &&
      (e.name === "NotFoundError" || e.name === "NoModificationAllowedError")
    ) {
      return;
    }
    throw e;
  }
}

async function writeManifest(keyDir: FileSystemDirectoryHandle, m: RunManifest): Promise<void> {
  const file = await keyDir.getFileHandle(manifestFileName(m.runId), { create: true });
  // createWritable writes to a swap file and replaces the manifest atomically on close.
  const writable = await file.createWritable();
  try {
    await writable.write(JSON.stringify(m));
    await writable.close();
  } catch (e) {
    await writable.abort().catch(() => undefined);
    throw e;
  }
}

interface StoredRun {
  keyDir: FileSystemDirectoryHandle;
  key: string;
  runId: string;
  manifest:
    | { kind: "ok"; m: RunManifest }
    | { kind: "invalid" }
    | { kind: "unreadable" }
    | { kind: "none" };
  arrows: { kind: "file"; size: number } | { kind: "unreadable" } | { kind: "none" };
  /**
   * One of its files was written within STALE_MS: a live worker may be writing it. A manifest is
   * empty from its creation until its first write lands, so a fresh run reads as invalid.
   */
  recent: boolean;
}

/**
 * What `read` takes from a stored file, and whether the file was written within STALE_MS; or
 * "unreadable" when another tab or an atomic replace got in the way.
 */
async function readStored<T>(
  handle: FileSystemFileHandle,
  read: (file: File) => T | Promise<T>,
): Promise<{ kind: "ok"; value: T; recent: boolean } | { kind: "unreadable" }> {
  try {
    const file = await handle.getFile();
    const value = await read(file);
    return { kind: "ok", value, recent: Date.now() - file.lastModified < STALE_MS };
  } catch {
    return { kind: "unreadable" };
  }
}

function parseStoredManifest(text: string, key: string, runId: string): StoredRun["manifest"] {
  const raw = ((): unknown => {
    try {
      return JSON.parse(text);
    } catch {
      return undefined;
    }
  })();
  const parsed = v.safeParse(RunManifestSchema, raw);
  return parsed.success && parsed.output.key === key && parsed.output.runId === runId
    ? { kind: "ok", m: parsed.output }
    : { kind: "invalid" };
}

/** Every run under /queries, or under one key directory. */
async function listRuns(
  dirs:
    | { kind: "all"; queries: FileSystemDirectoryHandle }
    | { kind: "key"; key: string; keyDir: FileSystemDirectoryHandle },
): Promise<StoredRun[]> {
  const keyDirs: { key: string; keyDir: FileSystemDirectoryHandle }[] = [];
  if (dirs.kind === "key") {
    keyDirs.push({ key: dirs.key, keyDir: dirs.keyDir });
  } else {
    for await (const [key, handle] of dirs.queries.entries()) {
      if (handle.kind === "directory") {
        keyDirs.push({ key, keyDir: handle });
      }
    }
  }
  const runs: StoredRun[] = [];
  for (const { key, keyDir } of keyDirs) {
    const files = new Map<
      string,
      { json: FileSystemFileHandle | "none"; arrows: FileSystemFileHandle | "none" }
    >();
    for await (const [name, handle] of keyDir.entries()) {
      const file = runFile(name);
      if (handle.kind !== "file" || file.kind === "other") {
        continue;
      }
      const entry = files.get(file.runId) ?? { json: "none", arrows: "none" };
      files.set(
        file.runId,
        file.kind === "manifest" ? { ...entry, json: handle } : { ...entry, arrows: handle },
      );
    }
    for (const [runId, { json, arrows }] of files) {
      const manifest = json === "none" ? "none" : await readStored(json, (f) => f.text());
      const data = arrows === "none" ? "none" : await readStored(arrows, (f) => f.size);
      runs.push({
        keyDir,
        key,
        runId,
        manifest:
          manifest === "none"
            ? { kind: "none" }
            : manifest.kind === "unreadable"
              ? manifest
              : parseStoredManifest(manifest.value, key, runId),
        arrows:
          data === "none"
            ? { kind: "none" }
            : data.kind === "unreadable"
              ? data
              : { kind: "file", size: data.value },
        recent:
          (manifest !== "none" && manifest.kind === "ok" && manifest.recent) ||
          (data !== "none" && data.kind === "ok" && data.recent),
      });
    }
  }
  return runs;
}

/** done + cacheable + the .arrows file is exactly as long as the manifest says. */
function reusable(
  run: StoredRun,
): run is StoredRun & { manifest: { kind: "ok"; m: DoneManifest } } {
  return (
    run.manifest.kind === "ok" &&
    run.manifest.m.state === "done" &&
    run.manifest.m.cacheability.kind === "cacheable" &&
    run.arrows.kind === "file" &&
    run.arrows.size === run.manifest.m.bytesStored
  );
}

async function liveWorkerLocks(): Promise<Set<string>> {
  const snapshot = await navigator.locks.query();
  return new Set(
    (snapshot.held ?? []).flatMap((lock) => (lock.name === undefined ? [] : [lock.name])),
  );
}

/**
 * Walk every run and count the reusable ones.
 * - count: remove nothing.
 * - sweep (boot): keep live workers' runs and reusable runs; remove everything else, including
 *   unparseable manifests, orphaned .arrows files and dead workers' unfinished runs.
 * - clear (Clear cache): remove reusable runs whoever owns them, this worker's runs and dead
 *   workers' runs; skip and count other live workers' runs.
 * A run whose files cannot be read, or whose owner cannot be read but which was written within
 * STALE_MS, is always kept: it may be a live run mid-write. Each run is handled in its own
 * try/catch; one bad entry never stops the walk. Key directories are never removed, so no other
 * tab can lose the directory it is about to write into.
 */
async function housekeep(
  queries: FileSystemDirectoryHandle,
  mode: "count" | "sweep" | "clear",
): Promise<{ stats: CacheStats; cleared: Extract<Cleared, { kind: "yes" }> }> {
  const runs = await listRuns({ kind: "all", queries });
  // Taken after every manifest was read: a worker takes its lock before it writes any run, so a
  // run whose worker holds no lock now really is a dead worker's.
  const live = mode === "count" ? new Set<string>() : await liveWorkerLocks();
  let reusableRuns = 0;
  let reusableBytes = 0;
  let cachedRuns = 0;
  let cachedBytes = 0;
  let otherRuns = 0;
  let otherBytes = 0;
  let skippedInUse = 0;
  for (const run of runs) {
    try {
      const isReusable = reusable(run);
      const owner: "this-worker" | "live-worker" | "dead-worker" | "unknown" =
        run.manifest.kind !== "ok"
          ? "unknown"
          : run.manifest.m.workerId === workerId
            ? "this-worker"
            : live.has(workerLockName(run.manifest.m.workerId))
              ? "live-worker"
              : "dead-worker";
      const unreadable = run.manifest.kind === "unreadable" || run.arrows.kind === "unreadable";
      // A run nobody can be named for that was just written may be a live run's first moments.
      const maybeLive = owner === "unknown" && run.recent;
      const decision: "keep" | "skip-in-use" | "remove" =
        mode === "count" || unreadable
          ? "keep"
          : maybeLive
            ? mode === "clear"
              ? "skip-in-use"
              : "keep"
            : mode === "sweep"
              ? owner === "this-worker" || owner === "live-worker" || isReusable
                ? "keep"
                : "remove"
              : isReusable || owner !== "live-worker"
                ? "remove"
                : "skip-in-use";
      if (decision === "remove") {
        await removeEntry(run.keyDir, arrowsFileName(run.runId), false);
        await removeEntry(run.keyDir, manifestFileName(run.runId), false);
        const bytes = run.arrows.kind === "file" ? run.arrows.size : 0;
        if (isReusable) {
          cachedRuns += 1;
          cachedBytes += bytes;
        } else {
          otherRuns += 1;
          otherBytes += bytes;
        }
      } else if (isReusable) {
        reusableRuns += 1;
        reusableBytes += run.manifest.m.bytesStored;
      } else if (decision === "skip-in-use") {
        skippedInUse += 1;
      }
    } catch {
      // A per-entry failure (another tab holds the file, the browser refused) skips that run.
    }
  }
  return {
    stats: { reusableRuns, reusableBytes, asOf: Date.now() },
    cleared: { kind: "yes", cachedRuns, cachedBytes, otherRuns, otherBytes, skippedInUse },
  };
}

// ---------------------------------------------------------------------------------------------
// Boot
// ---------------------------------------------------------------------------------------------

async function start(lakeUrl: string): Promise<void> {
  if (engine.s !== "new") {
    return;
  }
  const t0 = performance.now();
  const begin = (stage: EngineStage): void => {
    doing = stage;
    engine = { s: "booting" };
    post({ type: "engine", stage, at: Date.now() });
  };
  try {
    begin("loading-engine");
    const bindings = await createDuckDB(
      {
        base: {
          mainModule: WASM_URL,
          mainWorker: "",
        },
      },
      new VoidLogger(),
      BROWSER_RUNTIME,
    );
    let lastProgress = Number.NEGATIVE_INFINITY;
    await bindings.instantiate((p) => {
      // bytesTotal is the compressed content-length; bytesLoaded counts decompressed bytes.
      const now = performance.now();
      if (p.bytesLoaded > 0 && now - lastProgress >= 250) {
        lastProgress = now;
        post({ type: "engine-progress", unpackedBytes: Math.round(p.bytesLoaded) });
      }
    });
    bindings.open({ query: { queryPollingInterval: ENGINE_POLL_MS } });
    const conn = bindings.connect();
    const connId = conn.useUnsafe((_, id) => id);
    for (const setting of MEMORY_SQL) {
      conn.query<NoColumns>(setting);
    }

    begin("loading-extensions");
    for (const extension of EXTENSIONS) {
      conn.query<NoColumns>(`LOAD ${extension}`);
    }
    conn.query<NoColumns>(TIMEZONE_SQL);
    const probe = classify(conn, "select 1");
    if (probe.kind !== "statements" || probe.cacheability.kind !== "cacheable") {
      throw new Error(`statement classifier unavailable: ${probe.seen}`);
    }

    begin("attaching-lake");
    const url = URL.canParse(lakeUrl) ? new URL(lakeUrl) : "invalid";
    if (
      url === "invalid" ||
      !["http:", "https:"].includes(url.protocol) ||
      !url.href.endsWith("/")
    ) {
      throw new Error(`invalid lake URL: ${lakeUrl} (need an http(s) URL ending in /)`);
    }
    const lakeHref = url.href;
    const fingerprint = await readCatalogFingerprint(lakeHref).catch((e: unknown) => {
      // fetch rejects with a bare TypeError both when the request fails and when CORS forbids
      // reading the answer, so for a lake on another origin the message names both.
      const crossOrigin =
        e instanceof TypeError && url.origin !== location.origin
          ? ` (the lake is on another origin than this page, ${location.origin}: either the ` +
            "request failed, or the lake does not send Access-Control-Allow-Origin for it)"
          : "";
      throw new Error(
        `catalog not reachable: ${lakeHref}catalog.duckdb: ${errorText(e)}${crossOrigin}`,
      );
    });
    conn.query<NoColumns>(attachSql(lakeHref));

    begin("reading-catalog");
    const snapshot = conn.query<{ sid: Utf8; st: Utf8 }>(SNAPSHOT_SQL);
    const version = conn.query<{ v: Utf8; s: Utf8 }>(VERSION_SQL);
    const lake: LakeIdentity = {
      lakeUrl: lakeHref,
      snapshotId: textAt(snapshot, "sid", 0),
      snapshotTime: textAt(snapshot, "st", 0),
      catalogFingerprint: fingerprint,
      duckdbVersion: textAt(version, "v", 0),
      duckdbSourceId: textAt(version, "s", 0),
      wasmPackage: PACKAGE_VERSION,
    };
    const schemas = conn.query<{ schema_oid: Utf8; path: List<Utf8> }>(SCHEMAS_SQL);
    const schemaRows: SchemaRow[] = Array.from({ length: schemas.numRows }, (_, row) => ({
      schema_oid: textAt(schemas, "schema_oid", row),
      path: textListAt(schemas, "path", row),
    }));
    const columns = conn.query<{
      schema_oid: Utf8;
      table_name: Utf8;
      est_rows: Utf8;
      column_name: Utf8;
      data_type: Utf8;
      is_nullable: Bool;
    }>(COLUMNS_SQL);
    const columnRows: ColumnRow[] = Array.from({ length: columns.numRows }, (_, row) => ({
      schema_oid: textAt(columns, "schema_oid", row),
      table_name: textAt(columns, "table_name", row),
      est_rows: textAt(columns, "est_rows", row),
      column_name: textAt(columns, "column_name", row),
      data_type: textAt(columns, "data_type", row),
      is_nullable: boolAt(columns, "is_nullable", row),
    }));
    const catalog = buildCatalog(schemaRows, columnRows);
    const keywordTable = conn.query<{ keyword_name: Utf8; keyword_category: Utf8 }>(KEYWORDS_SQL);
    const keywords: string[] = [];
    const quoteWords: string[] = [];
    for (let row = 0; row < keywordTable.numRows; row += 1) {
      const name = textAt(keywordTable, "keyword_name", row);
      const category = textAt(keywordTable, "keyword_category", row);
      keywords.push(name);
      if (QUOTE_CATEGORIES.some((quoted) => quoted === category)) {
        quoteWords.push(name);
      }
    }

    begin("sweeping-cache");
    // The lifetime lock: acquired now, released only when this worker dies.
    await new Promise<void>((acquired, failed) => {
      navigator.locks
        .request(workerLockName(workerId), () => {
          acquired();
          return new Promise<never>(() => undefined);
        })
        .catch(failed);
    });
    const opfs = await navigator.storage.getDirectory();
    const root = await opfs.getDirectoryHandle(ROOT_DIR, { create: true });
    let queries = root;
    for (const name of QUERIES_PATH.slice(1)) {
      queries = await queries.getDirectoryHandle(name, { create: true });
    }
    // A sweep never fails boot: if the walk itself fails, count what is there instead.
    const swept = await housekeep(queries, "sweep").catch(() => housekeep(queries, "count"));

    doing = "worker";
    engine = {
      s: "ready",
      bindings,
      connId,
      conn,
      lake,
      cache: { kind: "on" },
      root,
      queries,
    };
    post({
      type: "ready",
      lake,
      catalog,
      keywords,
      quoteWords,
      cache: swept.stats,
      bootMs: performance.now() - t0,
    });
  } catch (e) {
    // `doing` is still the stage that failed: it becomes "worker" only after the last step.
    engineFailed(doing, duckdbErrorText(e));
  }
}

// ---------------------------------------------------------------------------------------------
// Submit
// ---------------------------------------------------------------------------------------------

type RunBase = Omit<RunningManifest, "state" | "phase" | "rowsStored" | "bytesStored">;

type Outcome =
  | {
      kind: "done";
      totalMs: number;
      firstRowsMs: number;
      rowsStored: number;
      bytesStored: number;
    }
  | { kind: "cancelled"; phase: Phase; rowsStored: number; bytesStored: number }
  | {
      kind: "failed";
      phase: Phase;
      error: RunError;
      cause: unknown;
      rowsStored: number;
      bytesStored: number;
      quota: Quota;
    };

/** This site's storage quota and use, when `e` says browser storage is full. */
async function quotaIfFull(e: unknown): Promise<Quota> {
  if (!storageFull(e)) {
    return { kind: "not-measured" };
  }
  const empty: StorageEstimate = {};
  const estimate = await navigator.storage.estimate().catch(() => empty);
  return estimate.quota === undefined || estimate.usage === undefined
    ? { kind: "not-measured" }
    : {
        kind: "measured",
        quotaBytes: Math.round(estimate.quota),
        usageBytes: Math.round(estimate.usage),
      };
}

const EOS = new Uint8Array([0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0]);

/**
 * Rows in the record batches of one IPC chunk. Each message's body is skipped explicitly: iterating
 * a MessageReader reads only metadata, and would read the next body as a message.
 */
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

/**
 * Close a result stream that was left before its zero-length end chunk. Until then every later
 * query on this connection fails with "Resource In Use"; a new pending query, drained to its end,
 * clears it. If this fails the connection is unusable and the engine fails.
 */
async function drain(ready: Ready): Promise<void> {
  const { bindings: b, connId: c } = ready;
  try {
    let header = b.startPendingQuery(c, "select 1", false);
    while (header === null) {
      await yieldToLoop();
      header = b.pollPendingQuery(c);
    }
    for (;;) {
      const chunk = b.fetchQueryResults(c);
      if (chunk === null) {
        await yieldToLoop();
      } else if (chunk.length === 0) {
        return;
      }
    }
  } catch (e) {
    engineFailed(
      "running-query",
      `could not reset the connection after an unfinished result: ${duckdbErrorText(e)}`,
    );
  }
}

/**
 * Execute the raw SQL and stream its result into <runId>.arrows, rewriting the running manifest
 * at most every HEARTBEAT_MS. Manifest writes are only ever awaited inline here, never from a
 * timer, so a heartbeat can never land after the terminal state. Never throws.
 */
async function execute(
  ready: Ready,
  run: ActiveRun,
  sql: string,
  keyDir: FileSystemDirectoryHandle,
  base: RunBase,
): Promise<Outcome> {
  const { bindings: b, connId: c } = ready;
  let phase: Phase = "waiting";
  let firstRows: { kind: "none" } | { kind: "after"; ms: number } = { kind: "none" };
  let rowsStored = 0;
  let bytesStored = 0;
  let lastBeat = Date.now();
  const heartbeat = async (force: boolean): Promise<void> => {
    const now = Date.now();
    if (force || now - lastBeat >= HEARTBEAT_MS) {
      lastBeat = now;
      await writeManifest(keyDir, {
        ...base,
        heartbeatAt: now,
        state: "running",
        phase,
        rowsStored,
        bytesStored,
      });
    }
  };
  const cancelRequested = (): boolean => run.cancelRequested;
  const failed = async (e: unknown): Promise<Outcome> => ({
    kind: "failed",
    phase,
    error: runError(e),
    cause: e,
    rowsStored,
    bytesStored,
    quota: await quotaIfFull(e),
  });
  const cancelled = (): Outcome => ({ kind: "cancelled", phase, rowsStored, bytesStored });

  // Waiting for the result's header. A heartbeat that fails here cancels the query and fails the
  // run as storage.
  const t0 = performance.now();
  let heartbeatFailure: { kind: "none" } | { kind: "failed"; error: unknown } = { kind: "none" };
  let header: Uint8Array;
  try {
    let pending = duck(() => b.startPendingQuery(c, sql, true));
    while (pending === null) {
      await yieldToLoop();
      if (cancelRequested() || heartbeatFailure.kind === "failed") {
        duck(() => b.cancelPendingQuery(c));
      }
      if (heartbeatFailure.kind === "none") {
        try {
          await heartbeat(false);
        } catch (e) {
          heartbeatFailure = { kind: "failed", error: e };
        }
      }
      pending = duck(() => b.pollPendingQuery(c));
    }
    header = pending;
  } catch (e) {
    if (heartbeatFailure.kind === "failed") {
      return failed(heartbeatFailure.error);
    }
    return e instanceof DuckDBCallError && e.message === "query was canceled"
      ? cancelled()
      : failed(e);
  }

  // The header (schema message), then each chunk, then EOS, through one sync handle. DuckDB does
  // most of a streaming query's work inside fetchQueryResults, so the run stays "waiting" until a
  // chunk with rows arrives, and only then reports "streaming", with that chunk already counted.
  let access: { kind: "none" } | { kind: "open"; handle: FileSystemSyncAccessHandle } = {
    kind: "none",
  };
  let streamOpen = true;
  let ended: { kind: "stored" } | { kind: "cancelled" } = { kind: "stored" };
  try {
    if (heartbeatFailure.kind === "failed") {
      throw heartbeatFailure.error;
    }
    const file = await keyDir.getFileHandle(arrowsFileName(base.runId), { create: true });
    const handle = await file.createSyncAccessHandle();
    access = { kind: "open", handle };
    handle.truncate(0);
    /**
     * Write all of `bytes` at `offset`. When storage is full Chromium's sync handle does not throw:
     * it returns a count that is not the length written (observed: one near 2^32), so any other
     * count is the quota error, and the file's own size says how much was really stored.
     */
    const writeAll = (bytes: Uint8Array, offset: number): number => {
      const written = handle.write(bytes, { at: offset });
      if (written !== bytes.length) {
        bytesStored = handle.getSize();
        throw new DOMException(
          `browser storage did not take a ${String(bytes.length)}-byte write at byte ` +
            `${String(offset)}: it is full`,
          "QuotaExceededError",
        );
      }
      bytesStored = offset + written;
      return bytesStored;
    };
    let at = writeAll(header, 0);
    for (;;) {
      const chunk = duck(() => b.fetchQueryResults(c));
      if (chunk === null) {
        await yieldToLoop();
        if (cancelRequested()) {
          ended = { kind: "cancelled" };
          break;
        }
        await heartbeat(false);
        continue;
      }
      if (chunk.length === 0) {
        streamOpen = false;
        break;
      }
      at = writeAll(chunk, at);
      const rows = chunkRows(chunk);
      rowsStored += rows;
      const started = phase === "waiting" && rows > 0;
      if (started) {
        phase = "streaming";
        firstRows = { kind: "after", ms: performance.now() - t0 };
      }
      await yieldToLoop();
      if (cancelRequested()) {
        ended = { kind: "cancelled" };
        break;
      }
      await heartbeat(started);
    }
    if (ended.kind === "stored") {
      writeAll(EOS, at);
      handle.flush();
      bytesStored = handle.getSize();
    }
    handle.close();
    access = { kind: "none" };
  } catch (e) {
    if (access.kind === "open") {
      try {
        access.handle.close();
      } catch {
        // Already closed or the file is gone; nothing more to release.
      }
    }
    // Measured before the partial file is removed, while storage is still as full as it got.
    const outcome = await failed(e);
    if (streamOpen && crashOf(e).kind === "none") {
      await drain(ready);
    }
    await removeEntry(keyDir, arrowsFileName(base.runId), false).catch(() => undefined);
    return outcome;
  }
  if (streamOpen) {
    await drain(ready);
  }
  if (ended.kind === "cancelled") {
    await removeEntry(keyDir, arrowsFileName(base.runId), false).catch(() => undefined);
    return cancelled();
  }
  const totalMs = performance.now() - t0;
  return {
    kind: "done",
    totalMs,
    firstRowsMs: firstRows.kind === "after" ? firstRows.ms : totalMs,
    rowsStored,
    bytesStored,
  };
}

async function submit(runId: string, sql: string, cache: CacheMode): Promise<void> {
  const submittedAt = Date.now();
  const reject = (reason: Extract<FromWorker, { type: "rejected" }>["reason"]): void => {
    post({ type: "rejected", requestedRunId: runId, reason });
  };
  // Synchronous checks, before any await, so a second submit or a cancel sees `active`.
  if (engine.s === "lake-changed") {
    reject("lake-changed");
    return;
  }
  if (engine.s !== "ready") {
    reject("not-ready");
    return;
  }
  if (active.kind === "clearing") {
    reject("clearing-cache");
    return;
  }
  if (active.kind !== "none") {
    reject("busy");
    return;
  }
  if (normalizeSql(sql) === "") {
    reject("empty-sql");
    return;
  }
  const run: ActiveRun = { kind: "run", runId, cancelRequested: false };
  active = run;
  doing = "running-query";
  const ready = engine;
  try {
    // Before accepted: any error is reported as run-failed.
    let prepared: Prepared;
    try {
      prepared = await prepare(ready, runId, sql, cache, submittedAt);
    } catch (e) {
      failIfCrashed(e, "running-query");
      post({ type: "run-failed", requestedRunId: runId, error: runError(e) });
      return;
    }
    if (prepared.kind === "settled") {
      return;
    }
    const { keyDir, base, parse } = prepared;
    const outcome = await execute(ready, run, sql, keyDir, base);
    const finishedAt = Date.now();
    const terminal: RunManifest =
      outcome.kind === "done"
        ? {
            ...base,
            heartbeatAt: finishedAt,
            state: "done",
            finishedAt,
            totalMs: outcome.totalMs,
            firstRowsMs: outcome.firstRowsMs,
            rowsStored: outcome.rowsStored,
            bytesStored: outcome.bytesStored,
          }
        : outcome.kind === "cancelled"
          ? {
              ...base,
              heartbeatAt: finishedAt,
              state: "cancelled",
              finishedAt,
              phase: outcome.phase,
              rowsStored: outcome.rowsStored,
              bytesStored: outcome.bytesStored,
            }
          : {
              ...base,
              heartbeatAt: finishedAt,
              state: "failed",
              finishedAt,
              phase: outcome.phase,
              error: outcome.error,
              rowsStored: outcome.rowsStored,
              bytesStored: outcome.bytesStored,
              quota: outcome.quota,
            };
    if (outcome.kind === "failed") {
      failIfCrashed(outcome.cause, "running-query");
    }
    // Before the terminal manifest, so the UI hears cache-off before it can see the result.
    // A statement that is not a SELECT may have changed session state (temp tables, settings,
    // macros), so cached results can no longer be trusted for this engine, however the run ended:
    // a run that fails part-way may already have run its earlier statements. Only a text the
    // classifier's parser rejected as a whole, and that then failed with a Parser Error, ran
    // nothing; that alone leaves the cache on.
    const ranNothing =
      parse === "rejected" &&
      outcome.kind === "failed" &&
      outcome.error.kind === "engine" &&
      ((p) => p.kind === "prefix" && p.prefix === "Parser Error")(
        duckdbErrorPrefix(outcome.error.message),
      );
    // Read through a call: the awaits in execute may have failed the engine (crash, drain failure).
    const engineNow = currentEngine();
    if (base.cacheability.kind === "not-select" && !ranNothing && engineNow.s === "ready") {
      engine = { ...engineNow, cache: { kind: "off" } };
      post({ type: "cache-off", becauseRunId: runId, cause: cacheOffCause(engineNow.conn, sql) });
    }
    try {
      await writeManifest(keyDir, terminal);
      if (outcome.kind === "done" && previous.kind === "run" && previous.runId === runId) {
        previous = { ...previous, keep: base.cacheability.kind === "cacheable" };
      }
      if (outcome.kind === "done" && base.cacheability.kind === "cacheable") {
        await removeSuperseded(base.key, keyDir, runId);
      }
    } catch (e) {
      // The manifest still says running. Removing the result frees the space a full storage
      // needs for a small failed manifest that says what happened; if even that cannot be
      // written, the UI hears it by message.
      await removeEntry(keyDir, arrowsFileName(runId), false).catch(() => undefined);
      const error: RunError = {
        kind: storageFull(e) ? "storage-full" : "storage",
        message:
          outcome.kind === "done"
            ? "the whole result was stored, but recording that it finished failed, so it was " +
              `deleted: ${errorText(e)}`
            : `could not record the run's end in browser storage: ${errorText(e)}`,
      };
      const recorded = await writeManifest(keyDir, {
        ...base,
        heartbeatAt: Date.now(),
        state: "failed",
        finishedAt: Date.now(),
        phase: outcome.kind === "done" ? "streaming" : outcome.phase,
        error,
        rowsStored: outcome.rowsStored,
        bytesStored: outcome.bytesStored,
        quota: await quotaIfFull(e),
      }).then(
        () => true,
        () => false,
      );
      if (!recorded) {
        post({ type: "run-failed", requestedRunId: runId, error });
      }
    }
  } finally {
    active = { kind: "none" };
    doing = "worker";
  }
  try {
    const counted = await housekeep(ready.queries, "count");
    post({ type: "cache", stats: counted.stats, cleared: { kind: "no" } });
  } catch {
    // Stats are refreshed again after the next run or clear.
  }
}

/**
 * Remove the reusable runs of `key` other than `runId`, which has just stored the same result
 * afresh ([Run fresh]). A cache hit only ever takes the newest, so older copies could never be
 * reused, yet they kept their storage and the cache bar counted them. Best effort: a run another
 * tab has open is skipped and swept later.
 */
async function removeSuperseded(
  key: string,
  keyDir: FileSystemDirectoryHandle,
  runId: string,
): Promise<void> {
  try {
    for (const run of await listRuns({ kind: "key", key, keyDir })) {
      if (run.runId !== runId && reusable(run)) {
        await removeEntry(keyDir, arrowsFileName(run.runId), false);
        await removeEntry(keyDir, manifestFileName(run.runId), false);
      }
    }
  } catch {
    // The copies stay; they are only wasted space.
  }
}

/** What prepare decided: answered already, or a fresh run to execute, with how it classified. */
type Prepared =
  | { kind: "settled" }
  | {
      kind: "run";
      keyDir: FileSystemDirectoryHandle;
      base: RunBase;
      parse: "rejected" | "parsed";
    };

/**
 * Submit steps 2 to 7: drop the previous run, check for a republish, key, look the key up in the
 * cache, classify, and write the running manifest. Posts accepted or rejected itself; returns
 * "run" only when a fresh run must execute, and "settled" when it has already answered.
 */
async function prepare(
  ready: Ready,
  runId: string,
  sql: string,
  cache: CacheMode,
  submittedAt: number,
): Promise<Prepared> {
  // Submitting replaces the UI's result view, so nobody reads the previous run's pages any more;
  // a page read still in flight fails and is dropped, because its run is no longer shown.
  if (previous.kind === "run" && !previous.keep) {
    await removeEntry(previous.keyDir, arrowsFileName(previous.runId), false);
    await removeEntry(previous.keyDir, manifestFileName(previous.runId), false);
  }
  previous = { kind: "none" };

  // A check that cannot be made (the network is down, the lake answers an error) is not a
  // republish: the run goes on and fails on its own reads if the lake really is gone.
  const attached = ready.lake.catalogFingerprint;
  if ((await readCatalogFingerprint(ready.lake.lakeUrl).catch(() => attached)) !== attached) {
    engine = { s: "lake-changed" };
    post({ type: "lake-changed" });
    post({ type: "rejected", requestedRunId: runId, reason: "lake-changed" });
    return { kind: "settled" };
  }

  const key = await sha256Hex(keyInput(ready.lake, sql));
  const keyDir = await ready.queries.getDirectoryHandle(key, { create: true });

  if (cache === "use" && ready.cache.kind === "on") {
    const hit = (await listRuns({ kind: "key", key, keyDir }))
      .filter(reusable)
      .sort((a, b) => b.manifest.m.finishedAt - a.manifest.m.finishedAt)[0];
    if (hit !== undefined) {
      post({
        type: "accepted",
        requestedRunId: runId,
        key,
        manifestRunId: hit.runId,
        source: "cache",
      });
      return { kind: "settled" };
    }
  }

  // Classified even with the cache off, to tell text that is only comments from a statement.
  const classified = classify(ready.conn, sql);
  if (classified.kind === "empty") {
    post({ type: "rejected", requestedRunId: runId, reason: "empty-sql" });
    return { kind: "settled" };
  }
  const { parse } = classified;
  const cacheability: Cacheability =
    ready.cache.kind === "off" ? { kind: "cache-off" } : classified.cacheability;

  const startedAt = Date.now();
  const base: RunBase = {
    formatVersion: FORMAT_VERSION,
    key,
    runId,
    workerId,
    sqlNormalized: normalizeSql(sql),
    lake: ready.lake,
    cacheability,
    submittedAt,
    startedAt,
    heartbeatAt: startedAt,
  };
  // Recorded before the first write, so a failed write is still cleaned up at the next submit.
  previous = { kind: "run", keyDir, runId, keep: false };
  await writeManifest(keyDir, {
    ...base,
    state: "running",
    phase: "waiting",
    rowsStored: 0,
    bytesStored: 0,
  });
  post({ type: "accepted", requestedRunId: runId, key, manifestRunId: runId, source: "fresh" });
  return { kind: "run", keyDir, base, parse };
}

// ---------------------------------------------------------------------------------------------
// Clear cache
// ---------------------------------------------------------------------------------------------

async function clearCache(): Promise<void> {
  if (engine.s !== "ready" || active.kind !== "none") {
    return;
  }
  const ready = engine;
  active = { kind: "clearing" };
  doing = "clearing-cache";
  try {
    const cleared = await housekeep(ready.queries, "clear");
    // Directories left by other format versions.
    for await (const name of ready.root.keys()) {
      if (name !== VERSION_DIR) {
        await removeEntry(ready.root, name, true).catch(() => undefined);
      }
    }
    if (previous.kind === "run") {
      previous = { kind: "none" };
    }
    post({ type: "cache", stats: cleared.stats, cleared: cleared.cleared });
  } catch (e) {
    // Only the walk of the OPFS root itself gets here; per-run failures are skipped inside.
    const counted = await housekeep(ready.queries, "count").catch(() => "unavailable" as const);
    if (counted !== "unavailable") {
      post({ type: "cache", stats: counted.stats, cleared: { kind: "no" } });
    }
    engineFailed("clearing-cache", `browser storage failed: ${errorText(e)}`);
  } finally {
    active = { kind: "none" };
    doing = "worker";
  }
}

// ---------------------------------------------------------------------------------------------
// Messages
// ---------------------------------------------------------------------------------------------

addEventListener("message", (e: MessageEvent<unknown>) => {
  const parsed = v.safeParse(ToWorkerSchema, e.data);
  if (!parsed.success) {
    engineFailed("worker", `invalid message: ${v.summarize(parsed.issues)}`);
    return;
  }
  const msg = parsed.output;
  switch (msg.type) {
    case "start":
      void start(msg.lakeUrl);
      return;
    case "submit":
      void submit(msg.runId, msg.sql, msg.cache);
      return;
    case "cancel":
      if (active.kind === "run" && active.runId === msg.runId) {
        active.cancelRequested = true;
      }
      return;
    case "clear-cache":
      void clearCache();
      return;
  }
});

// An error nothing caught, e.g. the wasm download's rejection, which escapes instantiate(): it is
// reported against what the worker was doing when it happened.
addEventListener("unhandledrejection", (e: PromiseRejectionEvent) => {
  const reason: unknown = e.reason;
  engineFailed(doing, errorText(reason));
});

addEventListener("error", (e: ErrorEvent) => {
  const error: unknown = e.error;
  engineFailed(doing, errorText(error ?? e.message));
});
