// The status lines where the text is computed, not a fixed string: thresholds that add a note and
// a button, the parts a done or failed run's line is assembled from, and the gates' priorities.
// Fixed per-state strings are reviewed in src/status.ts and seen end to end in tests/e2e.

import { Table, type TypeMap } from "apache-arrow";
import { describe, expect, it } from "vitest";
import type {
  DoneManifest,
  FailedManifest,
  LakeIdentity,
  RunningManifest,
} from "../../src/shared/protocol";
import {
  type CacheView,
  type CancelView,
  cacheLine,
  clearCacheGate,
  clearedNote,
  type DoneRunView,
  type EngineAction,
  type EngineView,
  engineLine,
  fmtAge,
  fmtBytes,
  fmtDateTime,
  fmtEstimate,
  type Gate,
  type PageView,
  pageCount,
  resultsFooter,
  type RunAction,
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
  catalogFingerprint: { kind: "on", value: 'W/"9c2000-19a8"|Sat, 15 Nov 2026 18:09:00 GMT|0' },
  duckdbVersion: "v2.0.0",
  duckdbSourceId: "abc123",
  wasmPackage: "1.33.1-dev115.0",
};
const base = {
  formatVersion: 5,
  key: KEY,
  runId: RUN_ID,
  workerId: "22222222-2222-4222-8222-222222222222",
  sqlNormalized: "select 1",
  lake,
  cacheability: { kind: "cacheable" },
  submittedAt: NOW - 5000,
  startedAt: NOW - 4100,
  heartbeatAt: NOW - 500,
} as const;
const running = (over: Partial<RunningManifest>): Extract<RunView, { s: "running" }> => ({
  s: "running",
  runId: RUN_ID,
  key: KEY,
  m: { ...base, state: "running", phase: "waiting", rowsStored: 0, bytesStored: 0, ...over },
  cancel: { kind: "not-requested" },
});
const done = (over: Partial<DoneManifest>): DoneManifest => ({
  ...base,
  state: "done",
  finishedAt: NOW - 21 * 3600 * 1000,
  totalMs: 1240,
  firstRowsMs: 1100,
  rowsStored: 20_000,
  bytesStored: 5_700_000,
  ...over,
});
const shown: PageView = { s: "shown", page: 0, table: new Table<TypeMap>(), skip: 0, readMs: 12 };
const fresh = (m: DoneManifest, cancel: CancelView = { kind: "not-requested" }): DoneRunView => ({
  s: "done",
  runId: RUN_ID,
  source: "fresh",
  m,
  page: shown,
  cancel,
});
const failed = (error: FailedManifest["error"], over: Partial<FailedManifest>): RunView => ({
  s: "failed",
  runId: RUN_ID,
  from: "manifest",
  m: {
    ...base,
    state: "failed",
    finishedAt: NOW,
    phase: "streaming",
    error,
    rowsStored: 0,
    bytesStored: 0,
    quota: { kind: "not-measured" },
    ...over,
  },
});
const full = { kind: "storage-full", message: "QuotaExceededError: full" } as const;
const cacheWith = (reusableBytes: number): CacheView => ({
  kind: "known",
  stats: { reusableRuns: reusableBytes > 0 ? 3 : 0, reusableBytes, asOf: NOW },
  cleared: { kind: "no" },
});
const NO_ADVICE =
  " — nothing is cached to clear: add a LIMIT or aggregate so the result is smaller";

describe("runLine", () => {
  const cases: [string, RunView, number, string, RunAction[]][] = [
    ["submitted", { s: "submitted", runId: RUN_ID, at: NOW - 5000 }, 0, "Submitting… 5.0 s", []],
    [
      "submitted past NO_REPLY_MS",
      { s: "submitted", runId: RUN_ID, at: NOW - 6200 },
      0,
      "Submitting… 6.2 s · no reply from engine for 6 s",
      ["restart-engine"],
    ],
    [
      "waiting at STALE_MS",
      running({ heartbeatAt: NOW - 2000 }),
      0,
      "Running · waiting for the first rows · 4.1 s",
      ["cancel"],
    ],
    [
      "streaming past STALE_MS",
      running({
        phase: "streaming",
        rowsStored: 41_000,
        bytesStored: 11_200_000,
        heartbeatAt: NOW - 2001,
      }),
      0,
      "Running · streaming rows to browser storage (DuckDB still running) · 41,000 rows · 11.2 MB · " +
        "4.1 s · no progress report for 2 s (engine busy in one step, e.g. downloading a file or " +
        "running an earlier statement)",
      ["cancel"],
    ],
    [
      "stopping at FORCE_STOP_AFTER_MS",
      { ...running({}), cancel: { kind: "requested", at: NOW - 3000 } },
      0,
      "Stopping… 3.0 s",
      [],
    ],
    [
      "stopping past FORCE_STOP_AFTER_MS",
      { ...running({}), cancel: { kind: "requested", at: NOW - 3001 } },
      0,
      "Stopping… 3.0 s",
      ["force-stop"],
    ],
    [
      "done, one row, uncacheable on both counts, cancelled too late",
      fresh(
        done({
          rowsStored: 1,
          cacheability: {
            kind: "uncacheable-select",
            volatile: ["random"],
            outsideLake: ["glob", "read_csv"],
          },
        }),
        { kind: "requested", at: NOW - 100 },
      ),
      0,
      "Done · 1 row · 5.7 MB · 1.24 s (first rows after 1.10 s) · not cached (can change between " +
        "runs: random; reads outside the lake: glob, read_csv) · finished before the cancel took effect",
      [],
    ],
    [
      "done, volatile only",
      fresh(
        done({
          cacheability: {
            kind: "uncacheable-select",
            volatile: ["now", "random"],
            outsideLake: [],
          },
        }),
      ),
      0,
      "Done · 20,000 rows · 5.7 MB · 1.24 s (first rows after 1.10 s) · not cached (can change " +
        "between runs: now, random)",
      [],
    ],
    // No rows: no first-rows time to report.
    [
      "done, no rows",
      fresh(done({ rowsStored: 0, bytesStored: 200 })),
      0,
      "Done · 0 rows · 200 B · 1.24 s",
      [],
    ],
    // A cached result was cacheable when stored: the not-cached suffix is for fresh runs only.
    [
      "done from the cache",
      {
        ...fresh(done({ cacheability: { kind: "not-select" } })),
        source: "cache",
      },
      0,
      `CACHED (not re-run) · stored ${fmtDateTime(NOW - 21 * 3600 * 1000)} (21 h ago) · snapshot 239 · ` +
        "20,000 rows · original run 1.24 s",
      ["run-fresh"],
    ],
    // DuckDB gives no LINE for a later statement, so the line says the text had several.
    [
      "engine error without a class, in a later statement",
      failed(
        { kind: "engine", message: "something odd" },
        { sqlNormalized: "select ';';\nselect 2;\nselect *\nfrom nope;\nselect 3" },
      ),
      0,
      "Failed (DuckDB error) (in a run of 4 statements; any before the failing one may already have run)",
      [],
    ],
    [
      "storage full near the quota",
      failed(full, {
        rowsStored: 2_263_033,
        bytesStored: 1_700_000_000,
        quota: { kind: "measured", quotaBytes: 1_800_000_000, usageBytes: 1_750_000_000 },
      }),
      0,
      "Failed: browser storage full after storing 2,263,033 rows · 1.7 GB (site storage used 1.8 GB " +
        `of the 1.8 GB this browser allows)${NO_ADVICE}`,
      [],
    ],
    // A private window holds site storage in memory and stops long before its stated quota.
    [
      "storage full far below the quota",
      failed(full, {
        rowsStored: 34_848_768,
        bytesStored: 2_097_056_632,
        quota: { kind: "measured", quotaBytes: 8_287_881_003, usageBytes: 1_850_000_000 },
      }),
      0,
      "Failed: browser storage full after storing 34,848,768 rows · 2.1 GB (site storage used 1.9 GB: " +
        "the browser refused more well before the 8.3 GB it says this site may use, as private " +
        `windows do)${NO_ADVICE}`,
      [],
    ],
    [
      "storage full with results cached",
      failed(full, { rowsStored: 1000, bytesStored: 24_000_000 }),
      849_000,
      "Failed: browser storage full after storing 1,000 rows · 24.0 MB — clear the cache (849 KB of " +
        "cached results) and run again",
      [],
    ],
    // With no manifest (it could not be written) there is no progress to report.
    [
      "storage full before any manifest",
      { s: "failed", runId: RUN_ID, from: "ui", error: full },
      0,
      `Failed: browser storage full${NO_ADVICE}`,
      [],
    ],
    [
      "cancelled while streaming",
      {
        s: "cancelled",
        runId: RUN_ID,
        how: "engine-stopped",
        m: {
          ...base,
          state: "cancelled",
          finishedAt: NOW,
          phase: "streaming",
          rowsStored: 41_000,
          bytesStored: 11_200_000,
        },
      },
      0,
      "Cancelled while streaming rows, after 41,000 rows · 11.2 MB (no result kept)",
      [],
    ],
  ];

  it.each(cases)("%s", (_label, view, cachedBytes, text, actions) => {
    const line = runLine(view, cacheWith(cachedBytes), NOW);
    expect({ text: line.text, actions: line.actions }).toEqual({ text, actions });
  });
});

describe("engineLine", () => {
  const loading = (since: number): EngineView => ({
    s: "loading",
    lakeUrl: lake.lakeUrl,
    stage: "loading-engine",
    since,
    progress: { kind: "unpacked", bytes: 12_300_000 },
  });
  it.each<[string, EngineView, string, EngineAction[]]>([
    [
      "loading at BOOT_STALL_MS",
      loading(NOW - 20_000),
      "Loading DuckDB engine from jsDelivr (≈7 MB download) · 12.3 MB unpacked… 20.0 s",
      [],
    ],
    [
      "starting past BOOT_STALL_MS",
      { s: "starting-worker", lakeUrl: lake.lakeUrl, since: NOW - 20_001 },
      "Starting worker… 20.0 s · taking unusually long",
      ["restart-engine"],
    ],
    [
      "ready with no republish check and the cache off",
      {
        s: "ready",
        lake: { ...lake, catalogFingerprint: { kind: "off" } },
        bootMs: 4200,
        cache: {
          kind: "off",
          cause: { kind: "statement", firstLine: "create temp table t as select 1 x" },
        },
      },
      "Ready in 4.2 s · lake http://localhost:5173/ · snapshot 239 (2026-11-15 18:09:00+00) · " +
        "DuckDB v2.0.0 (wasm 1.33.1-dev115.0) · memory limit 2 GB, no spilling · republish check off " +
        '(server sends no ETag/Last-Modified) · cache off: "create temp table t as select 1 x" may ' +
        "have changed session state — restart engine to re-enable",
      ["reset-engine"],
    ],
  ])("%s", (_label, view, text, actions) => {
    const line = engineLine(view, NOW);
    expect({ text: line.text, actions: line.actions }).toEqual({ text, actions });
  });
});

describe("gates", () => {
  const ready: EngineView = { s: "ready", lake, bootMs: 1, cache: { kind: "on" } };
  const clearing: CacheView = {
    kind: "clearing",
    stats: { reusableRuns: 0, reusableBytes: 0, asOf: NOW },
    since: NOW,
  };
  const reason = (gate: Gate): string => (gate.kind === "open" ? "open" : gate.reason);
  // Each blocked button says why in the ENGINE line's terms, and never asks for a Cancel that is
  // no longer offered.
  it.each<[string, EngineView, RunView, CacheView, string, string]>([
    [
      "starting",
      {
        s: "loading",
        lakeUrl: lake.lakeUrl,
        stage: "attaching-lake",
        since: NOW,
        progress: { kind: "none" },
      },
      { s: "idle" },
      cacheWith(0),
      "engine is starting…",
      "engine is starting…",
    ],
    [
      "failed",
      { s: "failed", at: "worker", error: "x" },
      { s: "idle" },
      cacheWith(0),
      "engine failed — see the ENGINE line (Retry)",
      "engine failed — see the ENGINE line (Retry)",
    ],
    [
      "running",
      ready,
      running({}),
      cacheWith(0),
      "a query is running — cancel it first",
      "a query is running",
    ],
    [
      "stopping",
      ready,
      { ...running({}), cancel: { kind: "requested", at: NOW } },
      cacheWith(0),
      "stopping the current query…",
      "a query is running",
    ],
    // The worker refuses a submit while it clears, so Run must not offer one.
    ["clearing", ready, { s: "idle" }, clearing, "clearing the cache…", "clearing…"],
    ["done", ready, fresh(done({})), cacheWith(0), "open", "open"],
  ])("%s", (_label, engine, run, cache, runReason, clearReason) => {
    expect([
      reason(runGate(engine, run, cache)),
      reason(clearCacheGate(engine, run, cache)),
    ]).toEqual([runReason, clearReason]);
  });
});

describe("cache bar and results footer", () => {
  it("counts reusable results, and says when a clear gets no reply", () => {
    const ready: EngineView = { s: "ready", lake, bootMs: 1, cache: { kind: "on" } };
    const stats = { reusableRuns: 1, reusableBytes: 41_200, asOf: NOW };
    expect(cacheLine({ kind: "known", stats, cleared: { kind: "no" } }, ready, NOW)).toMatch(
      /^Cache: 1 reusable result · 41\.2 KB in this browser \(as of \d\d:\d\d:\d\d\)$/,
    );
    expect(cacheLine({ kind: "clearing", stats, since: NOW - 6000 }, ready, NOW)).toMatch(
      / · Clearing… 6\.0 s · no reply from engine for 6 s$/,
    );
  });

  it("reports what a clear removed apart from what the bar counted, and what it skipped", () => {
    const cleared = (cachedRuns: number, otherRuns: number, skippedInUse: number): string =>
      clearedNote({
        kind: "yes",
        cachedRuns,
        cachedBytes: cachedRuns * 4_000_000,
        otherRuns,
        otherBytes: otherRuns * 999,
        skippedInUse,
      });
    expect([cleared(3, 0, 0), cleared(4, 1, 0), cleared(1, 0, 2)]).toEqual([
      "Cleared 3 cached results (12.0 MB)",
      "Cleared 4 cached results (16.0 MB) and 1 uncached result (999 B)",
      "Cleared 1 cached result (4.0 MB); 2 skipped (in use by another tab)",
    ]);
  });

  it("states the rows a page holds, of the manifest's total", () => {
    const total = done({ rowsStored: 6_023_970 });
    expect([
      resultsFooter(total, { ...shown, page: 6023, readMs: 4210 }, NOW),
      resultsFooter(done({ rowsStored: 1 }), shown, NOW),
      resultsFooter(done({ rowsStored: 0 }), shown, NOW),
      resultsFooter(total, { s: "loading", page: 1, since: NOW - 2100 }, NOW),
      resultsFooter(
        total,
        { s: "failed", page: 0, error: { kind: "incomplete", size: 10, expected: 5_700_000 } },
        NOW,
      ),
    ]).toEqual([
      "Rows 6,023,001–6,023,970 of 6,023,970 · read in 4.21 s",
      "Rows 1–1 of 1 · read in 0.01 s",
      "0 rows",
      "Reading rows 1,001–2,000 of 6,023,970 from browser storage… 2.1 s",
      "Could not read rows 1–1,000 of 6,023,970: the result file is incomplete (10 of 5,700,000 bytes)",
    ]);
    expect([0, 1, 1000, 1001, 6_023_970].map(pageCount)).toEqual([1, 1, 1, 2, 6024]);
  });
});

it("formats sizes, ages and estimates at their unit boundaries", () => {
  expect([999, 1000, 999_400, 999_949, 412_000_000, 2e9].map(fmtBytes)).toEqual([
    "999 B",
    "1.0 KB",
    "999 KB",
    "1.0 MB",
    "412 MB",
    "2.0 GB",
  ]);
  expect([999, 12_000, 300_000, 47 * 3600_000, 48 * 3600_000].map(fmtAge)).toEqual([
    "just now",
    "12 s ago",
    "5 min ago",
    "47 h ago",
    "2 d ago",
  ]);
  expect(["950", "12345", "999499", "999500", "1234567890", "n/a"].map(fmtEstimate)).toEqual([
    "950",
    "12.3K",
    "999K",
    "1.0M",
    "1.2B",
    "n/a",
  ]);
});
