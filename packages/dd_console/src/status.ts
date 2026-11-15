// Every line of status text the console shows, as pure functions of the UI model. Each status line
// is never empty and spells its state out in words; colour is only ever secondary. The UI renders
// `text`, then `detail` (a verbatim error in a <pre>, so DuckDB's caret lines up), then one button
// per action, and nothing else: what a state says and offers is decided here, and tested here.

import type { Table, TypeMap } from "apache-arrow";
import {
  BOOT_STALL_MS,
  type CacheOffCause,
  type CacheStats,
  type CancelledManifest,
  type Cleared,
  type DoneManifest,
  duckdbErrorPrefix,
  type EngineStage,
  type FailedAt,
  type FailedManifest,
  FORCE_STOP_AFTER_MS,
  type LakeIdentity,
  MEMORY_LIMIT_GB,
  NO_REPLY_MS,
  PAGE_ROWS,
  type RejectReason,
  type RunError,
  type RunningManifest,
  STALE_MS,
  WASM_DOWNLOAD_APPROX,
} from "./shared/protocol";
import { EXTENSIONS, splitStatements } from "./shared/sql";

// ---------------------------------------------------------------------------------------------
// UI model
// ---------------------------------------------------------------------------------------------

/** WebAssembly instantiate progress; it may never be reported. */
export type Progress = { kind: "none" } | { kind: "unpacked"; bytes: number };

/** `since` is epoch ms (Date.now()), like the worker's timestamps and the UI clock. */
export type EngineView =
  | { s: "starting-worker"; lakeUrl: string; since: number }
  | { s: "loading"; lakeUrl: string; stage: EngineStage; since: number; progress: Progress }
  | {
      s: "ready";
      lake: LakeIdentity;
      bootMs: number;
      cache: { kind: "on" } | { kind: "off"; cause: CacheOffCause };
    }
  /** [Reattach] starts a new worker. */
  | { s: "lake-changed"; lake: LakeIdentity }
  /** [Retry — start a new engine] starts a new worker. */
  | { s: "failed"; at: FailedAt; error: string };

export type CancelView = { kind: "not-requested" } | { kind: "requested"; at: number };

/**
 * The one page of a done result that is in memory. `page` is 0-based; `since` is epoch ms. A page
 * is read from browser storage on every move, so loading and failing are states of their own.
 */
export type PageView =
  | { s: "loading"; page: number; since: number }
  /** The page's rows are rows [skip, skip + PAGE_ROWS) of `table`, whole batches never sliced. */
  | { s: "shown"; page: number; table: Table<TypeMap>; skip: number; readMs: number }
  | { s: "failed"; page: number; error: PageError };

/** Why a page could not be read. */
export type PageError =
  { kind: "incomplete"; size: number; expected: number } | { kind: "invalid"; detail: string };

/**
 * Every non-idle variant carries the UI's runId. A poll applies its result only while the current
 * view is non-terminal and has the same runId, so a late read cannot overwrite a force stop.
 */
export type RunView =
  | { s: "idle" }
  | { s: "submitted"; runId: string; at: number }
  | { s: "running"; runId: string; key: string; m: RunningManifest; cancel: CancelView }
  | {
      s: "done";
      runId: string;
      source: "fresh" | "cache";
      m: DoneManifest;
      page: PageView;
      cancel: CancelView;
    }
  | { s: "failed"; runId: string; from: "manifest"; m: FailedManifest }
  /** A crash, a force stop, a read failure or run-failed: no manifest says why. */
  | { s: "failed"; runId: string; from: "ui"; error: RunError }
  | { s: "cancelled"; runId: string; how: "engine-stopped"; m: CancelledManifest }
  /** [Force stop], or any engine restart while the run was in flight. */
  | { s: "cancelled"; runId: string; how: "engine-restarted" }
  | { s: "rejected"; runId: string; reason: RejectReason }
  /**
   * A done result that was deleted while it was shown. This tab deleted it itself: Clear cache
   * removes every result it shows, and a new engine's startup sweep removes the uncached results
   * of the engine it replaced. Or another tab did (Clear cache, its startup sweep, or a fresh run
   * of the same SQL, which replaces the cached copy), which shows when a page read finds the file
   * gone.
   */
  | {
      s: "discarded";
      runId: string;
      why: "cache-cleared" | "engine-restarted" | "removed-elsewhere";
      rows: number;
    };

/** A run whose result is stored; one page of it at a time is in memory. */
export type DoneRunView = Extract<RunView, { s: "done" }>;

/** The run states that are still waiting on the engine. */
export type ActiveRunView = Extract<RunView, { s: "submitted" | "running" }>;

export function isActive(run: RunView): run is ActiveRunView {
  return run.s === "submitted" || run.s === "running";
}

/** What the cache bar knows: nothing before the first ready, then the worker's latest counts. */
export type CacheView =
  | { kind: "unknown" }
  | { kind: "known"; stats: CacheStats; cleared: Cleared }
  | { kind: "clearing"; stats: CacheStats; since: number };

// ---------------------------------------------------------------------------------------------
// Status lines
// ---------------------------------------------------------------------------------------------

/** "reset-engine" is a restart that loses session state (temp tables, settings) the user made. */
export type EngineAction = "restart-engine" | "reset-engine" | "reattach" | "retry";
export type RunAction = "cancel" | "force-stop" | "run-fresh" | "restart-engine";
/** A verbatim error shown under a line in a <pre>, or nothing. */
export type Detail = { kind: "none" } | { kind: "pre"; text: string };

export interface StatusLine<Action extends string> {
  text: string;
  detail: Detail;
  actions: readonly Action[];
}

const NO_DETAIL: Detail = { kind: "none" };

const FAILED_TEXT: Record<FailedAt, string> = {
  worker: "Engine FAILED (worker error):",
  "loading-engine": "Engine FAILED while loading the DuckDB engine:",
  "loading-extensions": "Engine FAILED while loading extensions:",
  "attaching-lake": "Engine FAILED while attaching the lake:",
  "reading-catalog": "Engine FAILED while reading the catalog:",
  "sweeping-cache": "Engine FAILED while checking the result cache:",
  "running-query": "Engine FAILED while running a query:",
  "clearing-cache": "Engine FAILED while clearing the cache:",
};

/** The ENGINE line. */
export function engineLine(view: EngineView, now: number): StatusLine<EngineAction> {
  switch (view.s) {
    case "starting-worker":
    case "loading": {
      const elapsed = now - view.since;
      const doing =
        view.s === "starting-worker"
          ? "Starting worker"
          : view.stage === "loading-engine"
            ? `Loading DuckDB engine from jsDelivr (${WASM_DOWNLOAD_APPROX} download)` +
              (view.progress.kind === "unpacked"
                ? ` · ${fmtBytes(view.progress.bytes)} unpacked`
                : "")
            : view.stage === "loading-extensions"
              ? `Loading extensions ${EXTENSIONS.join(", ")} from extensions.duckdb.org`
              : view.stage === "attaching-lake"
                ? `Attaching lake ${view.lakeUrl}catalog.duckdb`
                : view.stage === "reading-catalog"
                  ? "Reading catalog (schemas, tables, columns)"
                  : "Checking result cache in this browser";
      const stalled = elapsed > BOOT_STALL_MS;
      return {
        text: `${doing}… ${fmtElapsed(elapsed)}${stalled ? " · taking unusually long" : ""}`,
        detail: NO_DETAIL,
        actions: stalled ? ["restart-engine"] : [],
      };
    }
    case "ready": {
      const { lake } = view;
      const base =
        `Ready in ${fmtElapsed(view.bootMs)} · lake ${lake.lakeUrl} · snapshot ${lake.snapshotId} ` +
        `(${lake.snapshotTime}) · DuckDB ${lake.duckdbVersion} (wasm ${lake.wasmPackage}) · ` +
        `memory limit ${String(MEMORY_LIMIT_GB)} GB, no spilling`;
      const republish =
        lake.catalogFingerprint.kind === "off"
          ? " · republish check off (server sends no ETag/Last-Modified)"
          : "";
      const cacheOff =
        view.cache.kind === "off"
          ? ` · cache off: ${
              view.cache.cause.kind === "statement"
                ? `"${view.cache.cause.firstLine}"`
                : `one of the ${fmtCount(view.cache.cause.statements)} statements`
            } may have changed session state — restart engine to re-enable`
          : "";
      return {
        text: base + republish + cacheOff,
        detail: NO_DETAIL,
        actions: view.cache.kind === "off" ? ["reset-engine"] : [],
      };
    }
    case "lake-changed":
      return {
        text: `Lake was republished since this engine attached (it had snapshot ${view.lake.snapshotId})`,
        detail: NO_DETAIL,
        actions: ["reattach"],
      };
    case "failed":
      return {
        text: FAILED_TEXT[view.at],
        detail: { kind: "pre", text: view.error },
        actions: ["retry"],
      };
  }
}

const REJECT_TEXT: Record<RejectReason, string> = {
  "empty-sql": "Nothing to run (editor is empty or only comments)",
  "not-ready": "Engine not ready",
  busy: "Another query is running",
  "clearing-cache": "Not run: the cache was being cleared — run again",
  "lake-changed": "Not run: the lake was republished — reattach first",
};

/**
 * The RUN line. The cache bar's counts decide whether clearing the cache can help a run that
 * filled browser storage.
 */
export function runLine(view: RunView, cache: CacheView, now: number): StatusLine<RunAction> {
  switch (view.s) {
    case "idle":
      return {
        text:
          "Nothing running. Ctrl/Cmd+Enter or Run executes the whole editor; " +
          "only the last statement's result is shown.",
        detail: NO_DETAIL,
        actions: [],
      };
    case "submitted": {
      const elapsed = now - view.at;
      const silent = elapsed > NO_REPLY_MS;
      return {
        text:
          `Submitting… ${fmtElapsed(elapsed)}` +
          (silent ? ` · no reply from engine for ${fmtWholeSeconds(elapsed)}` : ""),
        detail: NO_DETAIL,
        actions: silent ? ["restart-engine"] : [],
      };
    }
    case "running": {
      const { m, cancel } = view;
      const sinceBeat = now - m.heartbeatAt;
      const stale =
        sinceBeat > STALE_MS
          ? ` · no progress report for ${fmtWholeSeconds(sinceBeat)} (engine busy in one step, ` +
            "e.g. downloading a file or running an earlier statement)"
          : "";
      if (cancel.kind === "requested") {
        const stopping = now - cancel.at;
        return {
          text: `Stopping… ${fmtElapsed(stopping)}${stale}`,
          detail: NO_DETAIL,
          actions: stopping > FORCE_STOP_AFTER_MS ? ["force-stop"] : [],
        };
      }
      const elapsed = fmtElapsed(now - m.startedAt);
      return {
        text:
          (m.phase === "waiting"
            ? `Running · waiting for the first rows · ${elapsed}`
            : "Running · streaming rows to browser storage (DuckDB still running) · " +
              `${fmtRows(m.rowsStored)} · ${fmtBytes(m.bytesStored)} · ${elapsed}`) + stale,
        detail: NO_DETAIL,
        actions: ["cancel"],
      };
    }
    case "done": {
      const { m } = view;
      const head =
        view.source === "fresh"
          ? `Done · ${fmtRows(m.rowsStored)} · ${fmtBytes(m.bytesStored)} · ${fmtDuration(m.totalMs)}` +
            (m.rowsStored > 0 ? ` (first rows after ${fmtDuration(m.firstRowsMs)})` : "")
          : `CACHED (not re-run) · stored ${fmtDateTime(m.finishedAt)} (${fmtAge(now - m.finishedAt)}) · ` +
            `snapshot ${m.lake.snapshotId} · ${fmtRows(m.rowsStored)} · original run ${fmtDuration(m.totalMs)}`;
      const c = m.cacheability;
      const notCached =
        view.source === "cache" || c.kind === "cacheable"
          ? ""
          : c.kind === "uncacheable-select"
            ? ` · not cached (${[
                ...(c.volatile.length > 0
                  ? [`can change between runs: ${c.volatile.join(", ")}`]
                  : []),
                ...(c.outsideLake.length > 0
                  ? [`reads outside the lake: ${c.outsideLake.join(", ")}`]
                  : []),
              ].join("; ")})`
            : c.kind === "explain"
              ? " · not cached (EXPLAIN output)"
              : c.kind === "not-select"
                ? " · not cached (statement may change session state, so it turned the cache off for the engine that ran it)"
                : " · not cached (the cache was off for the engine that ran it)";
      const lateCancel =
        view.cancel.kind === "requested" ? " · finished before the cancel took effect" : "";
      return {
        text: head + notCached + lateCancel,
        detail: NO_DETAIL,
        actions: view.source === "cache" ? ["run-fresh"] : [],
      };
    }
    case "failed":
      return view.from === "manifest"
        ? failedLine(view.m.error, { kind: "stored", m: view.m }, cache)
        : failedLine(view.error, { kind: "unknown" }, cache);
    case "cancelled":
      return {
        text:
          view.how === "engine-stopped"
            ? view.m.phase === "waiting"
              ? "Cancelled while waiting for the first rows (no result kept)"
              : `Cancelled while streaming rows, after ${fmtRows(view.m.rowsStored)} · ` +
                `${fmtBytes(view.m.bytesStored)} (no result kept)`
            : "Cancelled — engine was restarted; in-memory tables and settings were lost",
        detail: NO_DETAIL,
        actions: [],
      };
    case "rejected":
      return { text: REJECT_TEXT[view.reason], detail: NO_DETAIL, actions: [] };
    case "discarded":
      return {
        text:
          view.why === "cache-cleared"
            ? `Result discarded: Clear cache deleted it (${fmtRows(view.rows)}) — run again to see it`
            : view.why === "removed-elsewhere"
              ? `Result discarded: another tab deleted it (${fmtRows(view.rows)}) by clearing the ` +
                "cache, in its startup sweep, or by running the same SQL fresh — run again to see it"
              : `Result discarded: the engine was restarted, and a result that was not cached is ` +
                `deleted with the engine that ran it (${fmtRows(view.rows)}); temp tables and ` +
                "settings went with it too — run again to see it",
        detail: NO_DETAIL,
        actions: [],
      };
  }
}

/**
 * A failed run's line. A DuckDB error in text of several statements says so: DuckDB gives no LINE
 * for a later statement, and the ones before it may already have run. A full browser storage is
 * said in numbers: how far storing got, how much the site was using against the quota the browser
 * states (a private window refuses well before it), and whether clearing the cache could help.
 */
function failedLine(
  error: RunError,
  stored: { kind: "stored"; m: FailedManifest } | { kind: "unknown" },
  cache: CacheView,
): StatusLine<RunAction> {
  switch (error.kind) {
    case "engine": {
      const prefix = duckdbErrorPrefix(error.message);
      const statements =
        stored.kind === "stored" ? splitStatements(stored.m.sqlNormalized).length : 1;
      return {
        text:
          (prefix.kind === "prefix" ? `Failed: ${prefix.prefix}` : "Failed (DuckDB error)") +
          (statements > 1
            ? ` (in a run of ${fmtCount(statements)} statements; any before the failing one may ` +
              "already have run)"
            : ""),
        detail: { kind: "pre", text: error.message },
        actions: [],
      };
    }
    case "storage-full": {
      const cachedBytes = cache.kind === "unknown" ? 0 : cache.stats.reusableBytes;
      const progress =
        stored.kind === "stored"
          ? ` after storing ${fmtRows(stored.m.rowsStored)} · ${fmtBytes(stored.m.bytesStored)}` +
            ((q) =>
              q.kind === "not-measured"
                ? ""
                : q.usageBytes >= 0.9 * q.quotaBytes
                  ? ` (site storage used ${fmtBytes(q.usageBytes)} of the ` +
                    `${fmtBytes(q.quotaBytes)} this browser allows)`
                  : ` (site storage used ${fmtBytes(q.usageBytes)}: the browser refused more ` +
                    `well before the ${fmtBytes(q.quotaBytes)} it says this site may use, as ` +
                    "private windows do)")(stored.m.quota)
          : "";
      const advice =
        cachedBytes > 0
          ? ` — clear the cache (${fmtBytes(cachedBytes)} of cached results) and run again`
          : " — nothing is cached to clear: add a LIMIT or aggregate so the result is smaller";
      return {
        text: `Failed: browser storage full${progress}${advice}`,
        detail: { kind: "pre", text: error.message },
        actions: [],
      };
    }
    case "storage":
      return {
        text: "Failed (browser storage)",
        detail: { kind: "pre", text: error.message },
        actions: [],
      };
    case "removed":
      return {
        text:
          "Failed: result was removed from browser storage by another tab " +
          "(its Clear cache or startup sweep) — run again",
        detail: NO_DETAIL,
        actions: [],
      };
    case "internal":
      return {
        text: "Failed (internal)",
        detail: { kind: "pre", text: error.message },
        actions: [],
      };
  }
}

// ---------------------------------------------------------------------------------------------
// Buttons that can be disabled, with the reason shown next to them
// ---------------------------------------------------------------------------------------------

export type Gate = { kind: "open" } | { kind: "blocked"; reason: string };

/** Why a button that needs a ready engine is blocked, in the ENGINE line's terms. */
function engineBlocked(engine: Exclude<EngineView, { s: "ready" }>): Gate {
  switch (engine.s) {
    case "starting-worker":
    case "loading":
      return { kind: "blocked", reason: "engine is starting…" };
    case "lake-changed":
      return { kind: "blocked", reason: "lake was republished — Reattach first" };
    case "failed":
      return { kind: "blocked", reason: "engine failed — see the ENGINE line (Retry)" };
  }
}

/** Whether [Run] (and Ctrl/Cmd+Enter) may submit now. */
export function runGate(engine: EngineView, run: RunView, cache: CacheView): Gate {
  if (engine.s !== "ready") {
    return engineBlocked(engine);
  }
  if (run.s === "running" && run.cancel.kind === "requested") {
    return { kind: "blocked", reason: "stopping the current query…" };
  }
  if (run.s === "submitted" || run.s === "running") {
    return { kind: "blocked", reason: "a query is running — cancel it first" };
  }
  if (cache.kind === "clearing") {
    return { kind: "blocked", reason: "clearing the cache…" };
  }
  return { kind: "open" };
}

/** Whether [Clear cache] may be clicked now. */
export function clearCacheGate(engine: EngineView, run: RunView, cache: CacheView): Gate {
  if (engine.s !== "ready") {
    return engineBlocked(engine);
  }
  if (isActive(run)) {
    return { kind: "blocked", reason: "a query is running" };
  }
  if (cache.kind === "clearing") {
    return { kind: "blocked", reason: "clearing…" };
  }
  return { kind: "open" };
}

// ---------------------------------------------------------------------------------------------
// Cache bar and results footer
// ---------------------------------------------------------------------------------------------

/** The cache bar's count line; only reusable runs are counted. */
export function cacheLine(cache: CacheView, engine: EngineView, now: number): string {
  switch (cache.kind) {
    case "unknown":
      return engine.s === "failed"
        ? "Cache: not checked (the engine failed before checking it)"
        : "Cache: not checked yet (the engine checks it while it starts)";
    case "known":
    case "clearing": {
      const { stats } = cache;
      const count =
        `Cache: ${fmtCount(stats.reusableRuns)} reusable ${stats.reusableRuns === 1 ? "result" : "results"} · ` +
        `${fmtBytes(stats.reusableBytes)} in this browser (as of ${fmtClock(stats.asOf)})`;
      if (cache.kind === "known") {
        return count;
      }
      const elapsed = now - cache.since;
      return (
        `${count} · Clearing… ${fmtElapsed(elapsed)}` +
        (elapsed > NO_REPLY_MS ? ` · no reply from engine for ${fmtWholeSeconds(elapsed)}` : "")
      );
    }
  }
}

/**
 * What the last [Clear cache] removed: the cached results the bar counted, then any other result
 * files (the uncached result this tab showed, leftovers of closed tabs) apart, so the first count
 * matches the bar's.
 */
export function clearedNote(cleared: Extract<Cleared, { kind: "yes" }>): string {
  const results = (n: number, what: string): string =>
    `${fmtCount(n)} ${what} ${n === 1 ? "result" : "results"}`;
  return (
    `Cleared ${results(cleared.cachedRuns, "cached")} (${fmtBytes(cleared.cachedBytes)})` +
    (cleared.otherRuns > 0
      ? ` and ${results(cleared.otherRuns, "uncached")} (${fmtBytes(cleared.otherBytes)})`
      : "") +
    (cleared.skippedInUse > 0
      ? `; ${fmtCount(cleared.skippedInUse)} skipped (in use by another tab)`
      : "")
  );
}

/**
 * The results table's footer: which rows of the stored total this page holds, or that they are
 * being read, or why they could not be. The total is the manifest's, so it is known before any
 * page is read.
 */
export function resultsFooter(m: DoneManifest, view: PageView, now: number): string {
  const total = m.rowsStored;
  if (total === 0) {
    return "0 rows";
  }
  const first = Math.min(view.page * PAGE_ROWS, total - 1) + 1;
  const last = Math.min((view.page + 1) * PAGE_ROWS, total);
  const rows = `${fmtCount(first)}–${fmtCount(last)} of ${fmtCount(total)}`;
  switch (view.s) {
    case "loading":
      return `Reading rows ${rows} from browser storage… ${fmtElapsed(now - view.since)}`;
    case "shown":
      return `Rows ${rows} · read in ${fmtDuration(view.readMs)}`;
    case "failed":
      return `Could not read rows ${rows}: ${
        view.error.kind === "incomplete"
          ? `the result file is incomplete (${fmtCount(view.error.size)} of ${fmtCount(view.error.expected)} bytes)`
          : `the result file is unreadable (${view.error.detail})`
      }`;
  }
}

/** The number of pages a result of `rows` rows has; at least one, so page 1 of 1 for no rows. */
export function pageCount(rows: number): number {
  return Math.max(1, Math.ceil(rows / PAGE_ROWS));
}

// ---------------------------------------------------------------------------------------------
// Number, size, time
// ---------------------------------------------------------------------------------------------

/** 100352 → "100,352". */
export function fmtCount(n: number): string {
  return n.toLocaleString("en-US");
}

/** 1 → "1 row", 20000 → "20,000 rows". */
export function fmtRows(n: number): string {
  return `${fmtCount(n)} ${n === 1 ? "row" : "rows"}`;
}

/**
 * A table's estimated row count, from DuckDB as text, made short: "950", "12.3K", "6.0M", "1.2B".
 * Text that is not a whole number is shown as it came.
 */
export function fmtEstimate(rows: string): string {
  if (!/^\d+$/.test(rows)) {
    return rows;
  }
  const n = Number(rows);
  const short = (value: number, unit: string): string =>
    `${value < 99.95 ? value.toFixed(1) : value.toFixed(0)}${unit}`;
  return n < 1000
    ? rows
    : n < 999_500
      ? short(n / 1e3, "K")
      : n < 999_500_000
        ? short(n / 1e6, "M")
        : short(n / 1e9, "B");
}

/** Decimal units: 999 → "999 B", 41_200 → "41.2 KB", 412_000_000 → "412 MB". */
export function fmtBytes(bytes: number): string {
  if (bytes < 1000) {
    return `${String(bytes)} B`;
  }
  const units = ["KB", "MB", "GB", "TB"] as const;
  let value = bytes / 1000;
  let unit = 0;
  while (value >= 999.5 && unit < units.length - 1) {
    value /= 1000;
    unit += 1;
  }
  return `${value < 99.95 ? value.toFixed(1) : value.toFixed(0)} ${units[unit] ?? "TB"}`;
}

/** A running timer: 2140 → "2.1 s"; never negative. */
function fmtElapsed(ms: number): string {
  return `${(Math.max(0, ms) / 1000).toFixed(1)} s`;
}

/** A measured duration: 1240 → "1.24 s". */
function fmtDuration(ms: number): string {
  return `${(Math.max(0, ms) / 1000).toFixed(2)} s`;
}

/** 6400 → "6 s". */
function fmtWholeSeconds(ms: number): string {
  return `${String(Math.floor(Math.max(0, ms) / 1000))} s`;
}

/** How long ago: "just now", "12 s ago", "5 min ago", "21 h ago", "3 d ago". */
export function fmtAge(ms: number): string {
  const s = Math.floor(Math.max(0, ms) / 1000);
  return s < 1
    ? "just now"
    : s < 60
      ? `${String(s)} s ago`
      : s < 3600
        ? `${String(Math.floor(s / 60))} min ago`
        : s < 48 * 3600
          ? `${String(Math.floor(s / 3600))} h ago`
          : `${String(Math.floor(s / 86_400))} d ago`;
}

const two = (n: number): string => String(n).padStart(2, "0");

/** Local wall-clock time: "18:30:12". */
function fmtClock(epochMs: number): string {
  const d = new Date(epochMs);
  return `${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
}

/** Local date and time: "2026-11-14 18:30:12". */
export function fmtDateTime(epochMs: number): string {
  const d = new Date(epochMs);
  return `${String(d.getFullYear())}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${fmtClock(epochMs)}`;
}
