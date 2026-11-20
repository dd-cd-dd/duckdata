// Every status line the console can show, for every state of the UI model: never empty, never
// shared by two states, and saying what the spec says.

import { Table, type TypeMap } from "apache-arrow";
import { describe, expect, it } from "vitest";
import {
  type CancelledManifest,
  type DoneManifest,
  type FailedManifest,
  type LakeIdentity,
  type RunningManifest,
} from "../../src/shared/protocol";
import {
  type CacheView,
  type CancelView,
  cacheLine,
  clearCacheGate,
  clearedNote,
  type EngineView,
  engineLine,
  fmtAge,
  fmtBytes,
  fmtCount,
  fmtDateTime,
  fmtEstimate,
  fmtRows,
  type PageView,
  pageCount,
  resultsFooter,
  type RunView,
  runGate,
  runLine,
} from "../../src/status";

const NOW = 1_800_000_000_000;
const RUN_ID = "11111111-1111-4111-8111-111111111111";
const KEY = "a".repeat(64);
const lake: LakeIdentity = {
  lakeUrl: "http://localhost:5173/",
  snapshotId: "239",
  snapshotTime: "2026-11-15 18:09:00+00",
  catalogFingerprint: {
    kind: "on",
    value: 'W/"9c2000-19a8"|Sat, 15 Nov 2026 18:09:00 GMT|10240000',
  },
  duckdbVersion: "v2.0.0",
  duckdbSourceId: "abc123",
  wasmPackage: "1.33.1-dev115.0",
};
const base = {
  formatVersion: 5 as const,
  key: KEY,
  runId: RUN_ID,
  workerId: "22222222-2222-4222-8222-222222222222",
  sqlNormalized: "select 1",
  lake,
  cacheability: { kind: "cacheable" as const },
  submittedAt: NOW - 5000,
  startedAt: NOW - 4100,
  heartbeatAt: NOW - 500,
};
const running = (over: Partial<RunningManifest> = {}): RunningManifest => ({
  ...base,
  state: "running",
  phase: "waiting",
  rowsStored: 0,
  bytesStored: 0,
  ...over,
});
const done = (over: Partial<DoneManifest> = {}): DoneManifest => ({
  ...base,
  state: "done",
  finishedAt: NOW - 21 * 3600 * 1000,
  totalMs: 1240,
  firstRowsMs: 1100,
  rowsStored: 20_000,
  bytesStored: 5_700_000,
  ...over,
});
const failed = (
  error: FailedManifest["error"],
  over: Partial<FailedManifest> = {},
): FailedManifest => ({
  ...base,
  state: "failed",
  finishedAt: NOW,
  phase: "waiting",
  error,
  rowsStored: 0,
  bytesStored: 0,
  quota: { kind: "not-measured" },
  ...over,
});
const cancelledM = (phase: CancelledManifest["phase"]): CancelledManifest => ({
  ...base,
  state: "cancelled",
  finishedAt: NOW,
  phase,
  rowsStored: phase === "streaming" ? 41_000 : 0,
  bytesStored: phase === "streaming" ? 11_200_000 : 0,
});
/** The cache bar's view with `reusableBytes` of cached results. */
const cacheWith = (reusableBytes: number): CacheView => ({
  kind: "known",
  stats: { reusableRuns: reusableBytes > 0 ? 3 : 0, reusableBytes, asOf: NOW },
  cleared: { kind: "no" },
});
const table = new Table<TypeMap>();
const shown: PageView = { s: "shown", page: 0, table, skip: 0, readMs: 12 };
const notRequested = { kind: "not-requested" as const };

const engineFixtures: [string, EngineView][] = [
  ["starting", { s: "starting-worker", lakeUrl: lake.lakeUrl, since: NOW - 400 }],
  ["starting stalled", { s: "starting-worker", lakeUrl: lake.lakeUrl, since: NOW - 25_000 }],
  ...(
    [
      "loading-engine",
      "loading-extensions",
      "attaching-lake",
      "reading-catalog",
      "sweeping-cache",
    ] as const
  ).map((stage): [string, EngineView] => [
    stage,
    { s: "loading", lakeUrl: lake.lakeUrl, stage, since: NOW - 2100, progress: { kind: "none" } },
  ]),
  [
    "loading-engine progress",
    {
      s: "loading",
      lakeUrl: lake.lakeUrl,
      stage: "loading-engine",
      since: NOW - 2100,
      progress: { kind: "unpacked", bytes: 12_300_000 },
    },
  ],
  [
    "loading stalled",
    {
      s: "loading",
      lakeUrl: lake.lakeUrl,
      stage: "attaching-lake",
      since: NOW - 21_000,
      progress: { kind: "none" },
    },
  ],
  ["ready", { s: "ready", lake, bootMs: 4200, cache: { kind: "on" } }],
  [
    "ready no republish",
    {
      s: "ready",
      lake: { ...lake, catalogFingerprint: { kind: "off" } },
      bootMs: 4200,
      cache: { kind: "on" },
    },
  ],
  [
    "ready cache off",
    {
      s: "ready",
      lake,
      bootMs: 4200,
      cache: {
        kind: "off",
        cause: { kind: "statement", firstLine: "create temp table t as select 1 x" },
      },
    },
  ],
  [
    "ready cache off unnamed",
    {
      s: "ready",
      lake,
      bootMs: 4200,
      cache: { kind: "off", cause: { kind: "one-of", statements: 3 } },
    },
  ],
  ["lake-changed", { s: "lake-changed", lake }],
  ...(
    [
      "worker",
      "loading-engine",
      "loading-extensions",
      "attaching-lake",
      "reading-catalog",
      "sweeping-cache",
      "running-query",
      "clearing-cache",
    ] as const
  ).map((at): [string, EngineView] => [`failed ${at}`, { s: "failed", at, error: "boom" }]),
];

const runFixtures: [string, RunView][] = [
  ["idle", { s: "idle" }],
  ["submitted", { s: "submitted", runId: RUN_ID, at: NOW - 200 }],
  ["submitted silent", { s: "submitted", runId: RUN_ID, at: NOW - 6200 }],
  ["waiting", { s: "running", runId: RUN_ID, key: KEY, m: running(), cancel: notRequested }],
  [
    "streaming",
    {
      s: "running",
      runId: RUN_ID,
      key: KEY,
      m: running({ phase: "streaming", rowsStored: 41_000, bytesStored: 11_200_000 }),
      cancel: notRequested,
    },
  ],
  [
    "waiting stale",
    {
      s: "running",
      runId: RUN_ID,
      key: KEY,
      m: running({ heartbeatAt: NOW - 6000 }),
      cancel: notRequested,
    },
  ],
  [
    "stopping",
    {
      s: "running",
      runId: RUN_ID,
      key: KEY,
      m: running(),
      cancel: { kind: "requested", at: NOW - 1200 },
    },
  ],
  [
    "stopping long",
    {
      s: "running",
      runId: RUN_ID,
      key: KEY,
      m: running(),
      cancel: { kind: "requested", at: NOW - 3500 },
    },
  ],
  [
    "done fresh",
    {
      s: "done",
      runId: RUN_ID,
      source: "fresh",
      m: done(),
      page: shown,
      cancel: notRequested,
    },
  ],
  [
    "done cache",
    {
      s: "done",
      runId: RUN_ID,
      source: "cache",
      m: done(),
      page: shown,
      cancel: notRequested,
    },
  ],
  [
    "failed engine prefix",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed({
        kind: "engine",
        message:
          "Catalog Error: Table with name nope does not exist!\nLINE 1: select * from nope\n                      ^",
      }),
    },
  ],
  [
    "failed engine later statement",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed(
        {
          kind: "engine",
          message: 'Catalog Error: Table with name nope does not exist!\nDid you mean "pg_enum"?',
        },
        { sqlNormalized: "select 1;\nselect 2;\nselect *\nfrom nope;\nselect 3" },
      ),
    },
  ],
  [
    "failed engine plain",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed({ kind: "engine", message: "something odd" }),
    },
  ],
  [
    "failed storage",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed({ kind: "storage", message: "NoModificationAllowedError: locked" }),
    },
  ],
  [
    "failed quota",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed(
        { kind: "storage-full", message: "QuotaExceededError: full" },
        {
          phase: "streaming",
          rowsStored: 2_263_033,
          bytesStored: 1_700_000_000,
          quota: { kind: "measured", quotaBytes: 1_800_000_000, usageBytes: 1_750_000_000 },
        },
      ),
    },
  ],
  [
    "failed quota private window",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed(
        { kind: "storage-full", message: "QuotaExceededError: full" },
        {
          phase: "streaming",
          rowsStored: 34_848_768,
          bytesStored: 2_097_056_632,
          quota: { kind: "measured", quotaBytes: 8_287_881_003, usageBytes: 1_850_000_000 },
        },
      ),
    },
  ],
  [
    "failed quota unmeasured",
    {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed(
        { kind: "storage-full", message: "QuotaExceededError: full" },
        { phase: "streaming", rowsStored: 1000, bytesStored: 24_000_000 },
      ),
    },
  ],
  [
    "failed removed",
    {
      s: "failed",
      runId: RUN_ID,
      from: "ui",
      error: { kind: "removed" },
    },
  ],
  [
    "failed internal",
    {
      s: "failed",
      runId: RUN_ID,
      from: "ui",
      error: { kind: "internal", message: "engine crashed during the run: x" },
    },
  ],
  [
    "cancelled waiting",
    { s: "cancelled", runId: RUN_ID, how: "engine-stopped", m: cancelledM("waiting") },
  ],
  [
    "cancelled streaming",
    { s: "cancelled", runId: RUN_ID, how: "engine-stopped", m: cancelledM("streaming") },
  ],
  ["force stopped", { s: "cancelled", runId: RUN_ID, how: "engine-restarted" }],
  ...(["empty-sql", "not-ready", "busy", "clearing-cache", "lake-changed"] as const).map(
    (reason): [string, RunView] => [`rejected ${reason}`, { s: "rejected", runId: RUN_ID, reason }],
  ),
  ["discarded cleared", { s: "discarded", runId: RUN_ID, why: "cache-cleared", rows: 1001 }],
  ["discarded restarted", { s: "discarded", runId: RUN_ID, why: "engine-restarted", rows: 5000 }],
  ["discarded elsewhere", { s: "discarded", runId: RUN_ID, why: "removed-elsewhere", rows: 5000 }],
];

const engineText = (view: EngineView): string => engineLine(view, NOW).text;
const runText = (view: RunView): string => runLine(view, cacheWith(0), NOW).text;

describe("engineLine", () => {
  it("gives every EngineView a non-empty line no other view shares", () => {
    const lines = engineFixtures.map(([, view]) => engineText(view));
    expect(lines.every((line) => line.trim() !== "")).toBe(true);
    expect(new Set(lines).size).toBe(lines.length);
  });

  it("spells out each state", () => {
    const by = Object.fromEntries(
      engineFixtures.map(([name, view]) => [name, engineLine(view, NOW)]),
    );
    expect(by["starting"]?.text).toBe("Starting worker… 0.4 s");
    expect(by["loading-engine"]?.text).toBe(
      "Loading DuckDB engine from jsDelivr (≈7 MB download)… 2.1 s",
    );
    expect(by["loading-engine progress"]?.text).toBe(
      "Loading DuckDB engine from jsDelivr (≈7 MB download) · 12.3 MB unpacked… 2.1 s",
    );
    expect(by["loading-extensions"]?.text).toBe(
      "Loading extensions httpfs, ducklake, json, icu from extensions.duckdb.org… 2.1 s",
    );
    expect(by["attaching-lake"]?.text).toBe(
      "Attaching lake http://localhost:5173/catalog.duckdb… 2.1 s",
    );
    expect(by["reading-catalog"]?.text).toBe("Reading catalog (schemas, tables, columns)… 2.1 s");
    expect(by["sweeping-cache"]?.text).toBe("Checking result cache in this browser… 2.1 s");
    expect(by["ready"]?.text).toBe(
      "Ready in 4.2 s · lake http://localhost:5173/ · snapshot 239 (2026-11-15 18:09:00+00) · " +
        "DuckDB v2.0.0 (wasm 1.33.1-dev115.0) · memory limit 2 GB, no spilling",
    );
    expect(by["ready"]?.actions).toEqual([]);
    expect(by["ready no republish"]?.text).toMatch(
      / · republish check off \(server sends no ETag\/Last-Modified\)$/,
    );
    expect(by["ready cache off"]?.text).toMatch(
      / · cache off: "create temp table t as select 1 x" may have changed session state — restart engine to re-enable$/,
    );
    expect(by["ready cache off"]?.actions).toEqual(["reset-engine"]);
    expect(by["ready cache off unnamed"]?.text).toMatch(
      / · cache off: one of the 3 statements may have changed session state — restart engine to re-enable$/,
    );
    expect(by["lake-changed"]?.text).toBe(
      "Lake was republished since this engine attached (it had snapshot 239)",
    );
    expect(by["lake-changed"]?.actions).toEqual(["reattach"]);
    expect(by["failed attaching-lake"]).toEqual({
      text: "Engine FAILED while attaching the lake:",
      detail: { kind: "pre", text: "boom" },
      actions: ["retry"],
    });
    // A worker error can come at any time, so its line names no stage.
    expect(by["failed worker"]?.text).toBe("Engine FAILED (worker error):");
    expect(by["failed running-query"]?.text).toBe("Engine FAILED while running a query:");
    expect(by["failed clearing-cache"]?.text).toBe("Engine FAILED while clearing the cache:");
  });

  it("offers a restart only after BOOT_STALL_MS in one stage", () => {
    const view: EngineView = {
      s: "loading",
      lakeUrl: lake.lakeUrl,
      stage: "loading-engine",
      since: NOW,
      progress: { kind: "none" },
    };
    expect(engineLine(view, NOW + 20_000).actions).toEqual([]);
    expect(engineLine(view, NOW + 20_001).text).toMatch(/ 20\.0 s · taking unusually long$/);
    expect(engineLine(view, NOW + 20_001).actions).toEqual(["restart-engine"]);
    expect(engineText(engineFixtures[1]?.[1] ?? view)).toBe(
      "Starting worker… 25.0 s · taking unusually long",
    );
  });
});

describe("runLine", () => {
  it("gives every RunView a non-empty line no other view shares", () => {
    const lines = runFixtures.map(([, view]) => runText(view));
    expect(lines.every((line) => line.trim() !== "")).toBe(true);
    expect(new Set(lines).size).toBe(lines.length);
  });

  it("spells out each state, with the controls it offers", () => {
    const by = Object.fromEntries(
      runFixtures.map(([name, view]) => [name, runLine(view, cacheWith(0), NOW)]),
    );
    expect(by["idle"]?.text).toContain("only the last statement's result");
    expect(by["submitted"]).toEqual({
      text: "Submitting… 0.2 s",
      detail: { kind: "none" },
      actions: [],
    });
    expect(by["waiting"]).toMatchObject({
      text: "Running · waiting for the first rows · 4.1 s",
      actions: ["cancel"],
    });
    expect(by["streaming"]?.text).toBe(
      "Running · streaming rows to browser storage (DuckDB still running) · 41,000 rows · " +
        "11.2 MB · 4.1 s",
    );
    expect(by["stopping"]).toMatchObject({ text: "Stopping… 1.2 s", actions: [] });
    expect(by["stopping long"]?.actions).toEqual(["force-stop"]);
    expect(by["done fresh"]).toMatchObject({
      text: "Done · 20,000 rows · 5.7 MB · 1.24 s (first rows after 1.10 s)",
      actions: [],
    });
    expect(by["failed engine prefix"]?.text).toBe("Failed: Catalog Error");
    expect(by["failed engine prefix"]?.detail).toEqual({
      kind: "pre",
      text: "Catalog Error: Table with name nope does not exist!\nLINE 1: select * from nope\n                      ^",
    });
    // DuckDB gives no LINE for a later statement, so the line says the text had several.
    expect(by["failed engine later statement"]?.text).toBe(
      "Failed: Catalog Error (in a run of 4 statements; any before the failing one may already " +
        "have run)",
    );
    expect(by["failed engine plain"]?.text).toBe("Failed (DuckDB error)");
    expect(by["failed storage"]?.text).toBe("Failed (browser storage)");
    // Clearing an empty cache cannot help: the line says how far storing got and what to do.
    expect(by["failed quota"]?.text).toBe(
      "Failed: browser storage full after storing 2,263,033 rows · 1.7 GB (site storage used " +
        "1.8 GB of the 1.8 GB this browser allows) — nothing is cached to clear: add a LIMIT or " +
        "aggregate so the result is smaller",
    );
    // A private window holds site storage in memory and stops long before its stated quota.
    expect(by["failed quota private window"]?.text).toBe(
      "Failed: browser storage full after storing 34,848,768 rows · 2.1 GB (site storage used " +
        "1.9 GB: the browser refused more well before the 8.3 GB it says this site may use, as " +
        "private windows do) — nothing is cached to clear: add a LIMIT or aggregate so the " +
        "result is smaller",
    );
    expect(by["failed quota unmeasured"]?.text).toBe(
      "Failed: browser storage full after storing 1,000 rows · 24.0 MB — nothing is cached to " +
        "clear: add a LIMIT or aggregate so the result is smaller",
    );
    expect(by["failed removed"]).toEqual({
      text:
        "Failed: result was removed from browser storage by another tab " +
        "(its Clear cache or startup sweep) — run again",
      detail: { kind: "none" },
      actions: [],
    });
    expect(by["failed internal"]).toMatchObject({
      text: "Failed (internal)",
      detail: { kind: "pre", text: "engine crashed during the run: x" },
    });
    expect(by["cancelled waiting"]?.text).toBe(
      "Cancelled while waiting for the first rows (no result kept)",
    );
    expect(by["cancelled streaming"]?.text).toBe(
      "Cancelled while streaming rows, after 41,000 rows · 11.2 MB (no result kept)",
    );
    expect(by["force stopped"]?.text).toBe(
      "Cancelled — engine was restarted; in-memory tables and settings were lost",
    );
    expect(by["rejected empty-sql"]?.text).toBe(
      "Nothing to run (editor is empty or only comments)",
    );
    expect(by["rejected not-ready"]?.text).toBe("Engine not ready");
    expect(by["rejected busy"]?.text).toBe("Another query is running");
    expect(by["rejected clearing-cache"]?.text).toBe(
      "Not run: the cache was being cleared — run again",
    );
    expect(by["discarded cleared"]?.text).toBe(
      "Result discarded: Clear cache deleted it (1,001 rows) — run again to see it",
    );
    expect(by["discarded elsewhere"]?.text).toBe(
      "Result discarded: another tab deleted it (5,000 rows) by clearing the cache, in its " +
        "startup sweep, or by running the same SQL fresh — run again to see it",
    );
    expect(by["discarded restarted"]?.text).toBe(
      "Result discarded: the engine was restarted, and a result that was not cached is deleted " +
        "with the engine that ran it (5,000 rows); temp tables and settings went with it too — " +
        "run again to see it",
    );
    expect(by["rejected lake-changed"]?.text).toBe(
      "Not run: the lake was republished — reattach first",
    );
  });

  it("advises clearing the cache after a full storage only when something is cached", () => {
    const view: RunView = {
      s: "failed",
      runId: RUN_ID,
      from: "manifest",
      m: failed(
        { kind: "storage-full", message: "QuotaExceededError: full" },
        { phase: "streaming", rowsStored: 1000, bytesStored: 24_000_000 },
      ),
    };
    expect(runLine(view, cacheWith(849_000), NOW).text).toBe(
      "Failed: browser storage full after storing 1,000 rows · 24.0 MB — clear the cache " +
        "(849 KB of cached results) and run again",
    );
    // With no manifest (it could not be written) there is no progress to report.
    expect(
      runLine(
        {
          s: "failed",
          runId: RUN_ID,
          from: "ui",
          error: { kind: "storage-full", message: "QuotaExceededError: full" },
        },
        cacheWith(0),
        NOW,
      ).text,
    ).toBe(
      "Failed: browser storage full — nothing is cached to clear: add a LIMIT or aggregate so " +
        "the result is smaller",
    );
  });

  it("labels a cached result as not re-run, with its full storage date and age", () => {
    const line = runLine(
      {
        s: "done",
        runId: RUN_ID,
        source: "cache",
        m: done(),
        page: shown,
        cancel: notRequested,
      },
      cacheWith(0),
      NOW,
    );
    expect(line.text).toBe(
      `CACHED (not re-run) · stored ${fmtDateTime(NOW - 21 * 3600 * 1000)} (21 h ago) · ` +
        "snapshot 239 · 20,000 rows · original run 1.24 s",
    );
    expect(line.text).toMatch(/stored \d{4}-\d\d-\d\d \d\d:\d\d:\d\d /);
    expect(line.actions).toEqual(["run-fresh"]);
  });

  it("adds the not-cached and late-cancel suffixes in order", () => {
    const fresh = (m: DoneManifest, cancel: CancelView = notRequested) =>
      runText({ s: "done", runId: RUN_ID, source: "fresh", m, page: shown, cancel });
    expect(fresh(done({ rowsStored: 6_023_970, bytesStored: 1_600_000_000 }))).toBe(
      "Done · 6,023,970 rows · 1.6 GB · 1.24 s (first rows after 1.10 s)",
    );
    // No rows: no first-rows time to report.
    expect(fresh(done({ rowsStored: 0, bytesStored: 200 }))).toBe("Done · 0 rows · 200 B · 1.24 s");
    const uncacheable = (volatile: string[], outsideLake: string[]) =>
      done({ cacheability: { kind: "uncacheable-select", volatile, outsideLake } });
    expect(fresh(uncacheable(["now", "random"], []))).toMatch(
      / · not cached \(can change between runs: now, random\)$/,
    );
    expect(fresh(uncacheable([], ["read_csv"]))).toMatch(
      / · not cached \(reads outside the lake: read_csv\)$/,
    );
    expect(fresh(uncacheable(["random"], ["glob", "read_csv"]))).toMatch(
      / · not cached \(can change between runs: random; reads outside the lake: glob, read_csv\)$/,
    );
    // Past tense and about the engine that ran it, so it stays true after a restart.
    expect(fresh(done({ cacheability: { kind: "not-select" } }))).toMatch(
      / · not cached \(statement may change session state, so it turned the cache off for the engine that ran it\)$/,
    );
    expect(fresh(done({ cacheability: { kind: "explain" } }))).toMatch(
      / · not cached \(EXPLAIN output\)$/,
    );
    expect(fresh(done({ cacheability: { kind: "cache-off" } }))).toMatch(
      / · not cached \(the cache was off for the engine that ran it\)$/,
    );
    expect(
      fresh(uncacheable(["random"], []), {
        kind: "requested",
        at: NOW - 100,
      }),
    ).toMatch(
      / · not cached \(can change between runs: random\) · finished before the cancel took effect$/,
    );
    // A cached result was cacheable when stored; the not-cached suffix is for fresh runs only.
    expect(
      runText({
        s: "done",
        runId: RUN_ID,
        source: "cache",
        m: done({
          cacheability: { kind: "uncacheable-select", volatile: ["random"], outsideLake: [] },
        }),
        page: shown,
        cancel: notRequested,
      }),
    ).toMatch(/ · original run 1\.24 s$/);
  });

  it("does not depend on the page being read", () => {
    const pages: PageView[] = [
      { s: "loading", page: 3, since: NOW - 300 },
      shown,
      { s: "failed", page: 1, error: { kind: "invalid", detail: "x" } },
    ];
    const lines = pages.map((page) =>
      runText({ s: "done", runId: RUN_ID, source: "fresh", m: done(), page, cancel: notRequested }),
    );
    expect(new Set(lines).size).toBe(1);
  });

  it("notes a stale heartbeat only after STALE_MS", () => {
    const at = (beat: number): string =>
      runText({
        s: "running",
        runId: RUN_ID,
        key: KEY,
        m: running({ heartbeatAt: NOW - beat }),
        cancel: notRequested,
      });
    expect(at(2000)).toBe("Running · waiting for the first rows · 4.1 s");
    expect(at(2001)).toBe(
      "Running · waiting for the first rows · 4.1 s · no progress report for 2 s (engine busy in one step, " +
        "e.g. downloading a file or running an earlier statement)",
    );
    expect(at(6400)).toContain("no progress report for 6 s");
  });

  it("notes a silent engine only after NO_REPLY_MS, and offers a restart", () => {
    const at = (elapsed: number) =>
      runLine({ s: "submitted", runId: RUN_ID, at: NOW - elapsed }, cacheWith(0), NOW);
    expect(at(5000)).toMatchObject({ text: "Submitting… 5.0 s", actions: [] });
    expect(at(6200)).toMatchObject({
      text: "Submitting… 6.2 s · no reply from engine for 6 s",
      actions: ["restart-engine"],
    });
  });

  it("counts rows in the singular and plural", () => {
    expect(fmtRows(0)).toBe("0 rows");
    expect(fmtRows(1)).toBe("1 row");
    expect(fmtRows(2)).toBe("2 rows");
    expect(fmtRows(250_000)).toBe("250,000 rows");
    expect(
      runText({
        s: "done",
        runId: RUN_ID,
        source: "fresh",
        m: done({ rowsStored: 1 }),
        page: shown,
        cancel: notRequested,
      }),
    ).toMatch(/^Done · 1 row · /);
  });
});

describe("gates", () => {
  const ready: EngineView = {
    s: "ready",
    lake,
    bootMs: 1,
    cache: { kind: "on" },
  };
  const known: CacheView = {
    kind: "known",
    stats: { reusableRuns: 0, reusableBytes: 0, asOf: NOW },
    cleared: { kind: "no" },
  };

  it("says why Run is disabled", () => {
    const reason = (engine: EngineView, run: RunView, cache: CacheView = known): string => {
      const gate = runGate(engine, run, cache);
      return gate.kind === "open" ? "open" : gate.reason;
    };
    expect(reason(ready, { s: "idle" })).toBe("open");
    // Each engine state's reason matches what the ENGINE line says and offers.
    expect(reason(engineFixtures[0]?.[1] ?? ready, { s: "idle" })).toBe("engine is starting…");
    expect(
      reason(
        {
          s: "loading",
          lakeUrl: lake.lakeUrl,
          stage: "attaching-lake",
          since: NOW,
          progress: { kind: "none" },
        },
        { s: "idle" },
      ),
    ).toBe("engine is starting…");
    expect(reason({ s: "lake-changed", lake }, { s: "idle" })).toBe(
      "lake was republished — Reattach first",
    );
    expect(reason({ s: "failed", at: "worker", error: "x" }, { s: "idle" })).toBe(
      "engine failed — see the ENGINE line (Retry)",
    );
    expect(reason(ready, { s: "submitted", runId: RUN_ID, at: NOW })).toBe(
      "a query is running — cancel it first",
    );
    expect(reason(ready, runFixtures[3]?.[1] ?? { s: "idle" })).toBe(
      "a query is running — cancel it first",
    );
    // Once Cancel is clicked it is no longer offered, so the reason must not ask for it.
    expect(
      reason(ready, {
        s: "running",
        runId: RUN_ID,
        key: KEY,
        m: running(),
        cancel: { kind: "requested", at: NOW - 3200 },
      }),
    ).toBe("stopping the current query…");
    for (const [, view] of runFixtures.filter(([name]) =>
      /^(done|failed|cancelled|rejected|force|discarded)/.test(name),
    )) {
      expect(reason(ready, view)).toBe("open");
    }
    // The worker refuses a submit while it clears, so Run must not offer one.
    expect(
      reason(ready, { s: "idle" }, { kind: "clearing", stats: known.stats, since: NOW - 100 }),
    ).toBe("clearing the cache…");
  });

  it("says why Clear cache is disabled", () => {
    const reason = (engine: EngineView, run: RunView, cache: CacheView): string => {
      const gate = clearCacheGate(engine, run, cache);
      return gate.kind === "open" ? "open" : gate.reason;
    };
    expect(reason(ready, { s: "idle" }, known)).toBe("open");
    expect(reason({ s: "lake-changed", lake }, { s: "idle" }, known)).toBe(
      "lake was republished — Reattach first",
    );
    expect(reason({ s: "failed", at: "worker", error: "x" }, { s: "idle" }, known)).toBe(
      "engine failed — see the ENGINE line (Retry)",
    );
    expect(reason(ready, { s: "submitted", runId: RUN_ID, at: NOW }, known)).toBe(
      "a query is running",
    );
    expect(reason(ready, runFixtures[3]?.[1] ?? { s: "idle" }, known)).toBe("a query is running");
    expect(reason(ready, runFixtures[8]?.[1] ?? { s: "idle" }, known)).toBe("open");
  });
});

describe("cache bar", () => {
  const ready: EngineView = {
    s: "ready",
    lake,
    bootMs: 1,
    cache: { kind: "on" },
  };
  it("counts reusable results", () => {
    const line = (reusableRuns: number, reusableBytes: number): string =>
      cacheLine(
        {
          kind: "known",
          stats: { reusableRuns, reusableBytes, asOf: NOW },
          cleared: { kind: "no" },
        },
        ready,
        NOW,
      );
    expect(line(0, 0)).toMatch(
      /^Cache: 0 reusable results · 0 B in this browser \(as of \d\d:\d\d:\d\d\)$/,
    );
    expect(line(1, 41_200)).toMatch(/^Cache: 1 reusable result · 41\.2 KB in this browser /);
    expect(line(37, 412_000_000)).toMatch(/^Cache: 37 reusable results · 412 MB in this browser /);
    expect(cacheLine({ kind: "unknown" }, ready, NOW)).toBe(
      "Cache: not checked yet (the engine checks it while it starts)",
    );
    // After a failed boot nothing will check it, so the bar must not promise it.
    expect(
      cacheLine({ kind: "unknown" }, { s: "failed", at: "attaching-lake", error: "x" }, NOW),
    ).toBe("Cache: not checked (the engine failed before checking it)");
    expect(
      cacheLine(
        {
          kind: "clearing",
          stats: { reusableRuns: 2, reusableBytes: 10, asOf: NOW },
          since: NOW - 300,
        },
        ready,
        NOW,
      ),
    ).toMatch(/ · Clearing… 0\.3 s$/);
  });

  it("reports what a clear removed, and what it skipped", () => {
    const cleared = (cachedRuns: number, otherRuns: number, skippedInUse: number) =>
      clearedNote({
        kind: "yes",
        cachedRuns,
        cachedBytes: cachedRuns * 4_000_000,
        otherRuns,
        otherBytes: otherRuns * 999,
        skippedInUse,
      });
    expect(cleared(3, 0, 0)).toBe("Cleared 3 cached results (12.0 MB)");
    // The first count is the bar's reusable count; anything else is named apart.
    expect(cleared(4, 1, 0)).toBe(
      "Cleared 4 cached results (16.0 MB) and 1 uncached result (999 B)",
    );
    expect(cleared(1, 0, 1)).toBe(
      "Cleared 1 cached result (4.0 MB); 1 skipped (in use by another tab)",
    );
    expect(cleared(0, 2, 0)).toBe("Cleared 0 cached results (0 B) and 2 uncached results (2.0 KB)");
  });
});

describe("results footer", () => {
  const total = done({ rowsStored: 6_023_970 });
  it("states the rows this page holds, of the manifest's total", () => {
    expect(resultsFooter(total, { s: "shown", page: 0, table, skip: 0, readMs: 12 }, NOW)).toBe(
      "Rows 1–1,000 of 6,023,970 · read in 0.01 s",
    );
    expect(
      resultsFooter(total, { s: "shown", page: 6023, table, skip: 0, readMs: 4210 }, NOW),
    ).toBe("Rows 6,023,001–6,023,970 of 6,023,970 · read in 4.21 s");
    expect(resultsFooter(done({ rowsStored: 1 }), shown, NOW)).toBe(
      "Rows 1–1 of 1 · read in 0.01 s",
    );
    expect(resultsFooter(done({ rowsStored: 0, bytesStored: 100 }), shown, NOW)).toBe("0 rows");
  });

  it("says while a page is being read, and why one could not be", () => {
    expect(resultsFooter(total, { s: "loading", page: 1, since: NOW - 2100 }, NOW)).toBe(
      "Reading rows 1,001–2,000 of 6,023,970 from browser storage… 2.1 s",
    );
    expect(
      resultsFooter(
        total,
        { s: "failed", page: 0, error: { kind: "incomplete", size: 10, expected: 5_700_000 } },
        NOW,
      ),
    ).toBe(
      "Could not read rows 1–1,000 of 6,023,970: the result file is incomplete (10 of 5,700,000 bytes)",
    );
    expect(
      resultsFooter(
        total,
        { s: "failed", page: 0, error: { kind: "invalid", detail: "bad" } },
        NOW,
      ),
    ).toBe("Could not read rows 1–1,000 of 6,023,970: the result file is unreadable (bad)");
  });

  it("pages in PAGE_ROWS", () => {
    expect([0, 1, 1000, 1001, 250_000, 6_023_970].map(pageCount)).toEqual([1, 1, 1, 2, 250, 6024]);
  });
});

describe("formatting", () => {
  it("formats counts, sizes and ages", () => {
    expect(fmtCount(1234567)).toBe("1,234,567");
    expect(
      [0, 999, 1000, 41_200, 999_400, 999_949, 5_700_000, 412_000_000, 2e9].map(fmtBytes),
    ).toEqual([
      "0 B",
      "999 B",
      "1.0 KB",
      "41.2 KB",
      "999 KB",
      "1.0 MB",
      "5.7 MB",
      "412 MB",
      "2.0 GB",
    ]);
    expect([0, 999, 12_000, 300_000, 21 * 3600_000, 3 * 86_400_000].map(fmtAge)).toEqual([
      "just now",
      "just now",
      "12 s ago",
      "5 min ago",
      "21 h ago",
      "3 d ago",
    ]);
  });

  it("shortens estimated row counts", () => {
    expect(
      ["0", "950", "12345", "999499", "6012345", "1234567890", "n/a"].map(fmtEstimate),
    ).toEqual(["0", "950", "12.3K", "999K", "6.0M", "1.2B", "n/a"]);
  });
});
