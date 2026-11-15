// Every status line the console can show, for every state of the UI model: never empty, never
// shared by two states, and saying what the spec says.

import { Table, type TypeMap } from "apache-arrow";
import { describe, expect, it } from "vitest";
import {
  type CancelledManifest,
  type DoneManifest,
  type FailedManifest,
  type LakeIdentity,
  LIMITS,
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
  duckdbVersion: "v2.0.0",
  duckdbSourceId: "abc123",
  wasmPackage: "1.33.1-dev115.0",
};
const base = {
  formatVersion: 1 as const,
  key: KEY,
  runId: RUN_ID,
  workerId: "22222222-2222-4222-8222-222222222222",
  sqlNormalized: "select 1",
  lake,
  cacheability: { kind: "cacheable" as const },
  limits: { maxRows: LIMITS.maxRows, maxBytes: LIMITS.maxBytes },
  submittedAt: NOW - 5000,
  startedAt: NOW - 4100,
  heartbeatAt: NOW - 500,
};
const running = (over: Partial<RunningManifest> = {}): RunningManifest => ({
  ...base,
  state: "running",
  phase: "executing",
  rowsStored: 0,
  bytesStored: 0,
  ...over,
});
const done = (over: Partial<DoneManifest> = {}): DoneManifest => ({
  ...base,
  state: "done",
  finishedAt: NOW - 21 * 3600 * 1000,
  executeMs: 1100,
  storeMs: 140,
  rowsStored: 20_000,
  bytesStored: 5_700_000,
  stop: "complete",
  ...over,
});
const failed = (error: FailedManifest["error"]): FailedManifest => ({
  ...base,
  state: "failed",
  finishedAt: NOW,
  phase: "executing",
  error,
});
const cancelledM = (phase: CancelledManifest["phase"]): CancelledManifest => ({
  ...base,
  state: "cancelled",
  finishedAt: NOW,
  phase,
});
const table = new Table<TypeMap>();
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
  ["ready", { s: "ready", lake, bootMs: 4200, republishCheck: "on", cache: { kind: "on" } }],
  [
    "ready no republish",
    { s: "ready", lake, bootMs: 4200, republishCheck: "off", cache: { kind: "on" } },
  ],
  [
    "ready cache off",
    {
      s: "ready",
      lake,
      bootMs: 4200,
      republishCheck: "on",
      cache: { kind: "off", sqlFirstLine: "create temp table t as select 1 x" },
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
    ] as const
  ).map((at): [string, EngineView] => [`failed ${at}`, { s: "failed", at, error: "boom" }]),
];

const runFixtures: [string, RunView][] = [
  ["idle", { s: "idle" }],
  ["submitted", { s: "submitted", runId: RUN_ID, at: NOW - 200 }],
  ["submitted silent", { s: "submitted", runId: RUN_ID, at: NOW - 6200 }],
  ["executing", { s: "running", runId: RUN_ID, key: KEY, m: running(), cancel: notRequested }],
  [
    "storing",
    {
      s: "running",
      runId: RUN_ID,
      key: KEY,
      m: running({ phase: "storing", rowsStored: 41_000, bytesStored: 11_200_000 }),
      cancel: notRequested,
    },
  ],
  [
    "executing stale",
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
    "reading",
    {
      s: "reading-result",
      runId: RUN_ID,
      key: KEY,
      source: "fresh",
      bytes: 5_700_000,
      cancel: notRequested,
    },
  ],
  [
    "done fresh",
    {
      s: "done",
      runId: RUN_ID,
      source: "fresh",
      m: done(),
      table,
      page: 0,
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
      table,
      page: 0,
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
      m: failed({ kind: "storage", message: "QuotaExceededError: full" }),
    },
  ],
  [
    "failed removed",
    {
      s: "failed",
      runId: RUN_ID,
      from: "ui",
      error: { kind: "removed", message: "Result was removed" },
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
    "cancelled executing",
    { s: "cancelled", runId: RUN_ID, how: "engine-stopped", m: cancelledM("executing") },
  ],
  [
    "cancelled storing",
    { s: "cancelled", runId: RUN_ID, how: "engine-stopped", m: cancelledM("storing") },
  ],
  ["force stopped", { s: "cancelled", runId: RUN_ID, how: "force-stopped-engine-restarted" }],
  ...(["empty-sql", "not-ready", "busy", "lake-changed", "cancelled-before-start"] as const).map(
    (reason): [string, RunView] => [`rejected ${reason}`, { s: "rejected", runId: RUN_ID, reason }],
  ),
];

const engineText = (view: EngineView): string => engineLine(view, NOW).text;
const runText = (view: RunView): string => runLine(view, NOW).text;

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
      "Loading extensions httpfs, ducklake, json from extensions.duckdb.org… 2.1 s",
    );
    expect(by["attaching-lake"]?.text).toBe(
      "Attaching lake http://localhost:5173/catalog.duckdb… 2.1 s",
    );
    expect(by["reading-catalog"]?.text).toBe("Reading catalog (schemas, tables, columns)… 2.1 s");
    expect(by["sweeping-cache"]?.text).toBe("Checking result cache in this browser… 2.1 s");
    expect(by["ready"]?.text).toBe(
      "Ready in 4.2 s · lake http://localhost:5173/ · snapshot 239 (2026-11-15 18:09:00+00) · " +
        "DuckDB v2.0.0 (wasm 1.33.1-dev115.0)",
    );
    expect(by["ready"]?.actions).toEqual([]);
    expect(by["ready no republish"]?.text).toMatch(
      / · republish check off \(server sends no ETag\/Last-Modified\)$/,
    );
    expect(by["ready cache off"]?.text).toMatch(
      / · cache off: "create temp table t as select 1 x" may have changed session state — restart engine to re-enable$/,
    );
    expect(by["ready cache off"]?.actions).toEqual(["restart-engine"]);
    expect(by["lake-changed"]?.text).toBe(
      "Lake was republished since this engine attached (it had snapshot 239)",
    );
    expect(by["lake-changed"]?.actions).toEqual(["reattach"]);
    expect(by["failed attaching-lake"]).toEqual({
      text: "Engine FAILED while attaching the lake:",
      detail: { kind: "pre", text: "boom" },
      actions: ["retry"],
    });
    expect(by["failed worker"]?.text).toBe("Engine FAILED while starting the worker:");
    expect(by["failed running-query"]?.text).toBe("Engine FAILED while running a query:");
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
    const by = Object.fromEntries(runFixtures.map(([name, view]) => [name, runLine(view, NOW)]));
    expect(by["idle"]?.text).toContain("only the last statement's result");
    expect(by["submitted"]).toEqual({
      text: "Submitting… 0.2 s",
      detail: { kind: "none" },
      actions: [],
    });
    expect(by["executing"]).toMatchObject({
      text: "Running · executing · 4.1 s",
      actions: ["cancel"],
    });
    expect(by["storing"]?.text).toBe("Running · storing · 41,000 rows · 11.2 MB · 4.1 s");
    expect(by["stopping"]).toMatchObject({ text: "Stopping… 1.2 s", actions: [] });
    expect(by["stopping long"]?.actions).toEqual(["force-stop"]);
    expect(by["reading"]?.text).toBe("Reading stored result (5.7 MB) from browser storage…");
    expect(by["done fresh"]).toMatchObject({
      text: "Done · 20,000 rows · 5.7 MB · 1.24 s (execute 1.10 s, store 0.14 s)",
      actions: [],
    });
    expect(by["failed engine prefix"]?.text).toBe("Failed: Catalog Error");
    expect(by["failed engine prefix"]?.detail).toEqual({
      kind: "pre",
      text: "Catalog Error: Table with name nope does not exist!\nLINE 1: select * from nope\n                      ^",
    });
    expect(by["failed engine plain"]?.text).toBe("Failed (DuckDB error)");
    expect(by["failed storage"]?.text).toBe("Failed (browser storage)");
    expect(by["failed quota"]?.text).toBe("Failed (browser storage) — clear the cache");
    expect(by["failed removed"]).toEqual({
      text: "Failed: result was removed from browser storage (cache cleared or swept by another tab) — run again",
      detail: { kind: "none" },
      actions: [],
    });
    expect(by["failed internal"]).toMatchObject({
      text: "Failed (internal)",
      detail: { kind: "pre", text: "engine crashed during the run: x" },
    });
    expect(by["cancelled executing"]?.text).toBe("Cancelled while executing (no result kept)");
    expect(by["cancelled storing"]?.text).toBe("Cancelled while storing (no result kept)");
    expect(by["force stopped"]?.text).toBe(
      "Cancelled — engine was restarted; in-memory tables and settings were lost",
    );
    expect(by["rejected empty-sql"]?.text).toBe("Nothing to run (editor is empty)");
    expect(by["rejected not-ready"]?.text).toBe("Engine not ready");
    expect(by["rejected busy"]?.text).toBe("Another query is running");
    expect(by["rejected lake-changed"]?.text).toBe(
      "Not run: the lake was republished — reattach first",
    );
    expect(by["rejected cancelled-before-start"]?.text).toBe(
      "Cancelled before it started (nothing ran)",
    );
  });

  it("labels a cached result as not re-run, with its full storage date and age", () => {
    const line = runLine(
      {
        s: "done",
        runId: RUN_ID,
        source: "cache",
        m: done(),
        table,
        page: 0,
        cancel: notRequested,
      },
      NOW,
    );
    expect(line.text).toBe(
      `CACHED (not re-run) · stored ${fmtDateTime(NOW - 21 * 3600 * 1000)} (21 h ago) · ` +
        "snapshot 239 · 20,000 rows · original run 1.24 s",
    );
    expect(line.text).toMatch(/stored \d{4}-\d\d-\d\d \d\d:\d\d:\d\d /);
    expect(line.actions).toEqual(["run-fresh"]);
  });

  it("adds the truncation, not-cached and late-cancel suffixes in order", () => {
    const fresh = (m: DoneManifest, cancel: CancelView = notRequested) =>
      runText({ s: "done", runId: RUN_ID, source: "fresh", m, table, page: 0, cancel });
    expect(fresh(done({ stop: "max-rows", rowsStored: 100_352 }))).toMatch(
      /^Done · 100,352 rows · .* · TRUNCATED at 100,352 rows \(row limit\)$/,
    );
    expect(fresh(done({ stop: "max-bytes", bytesStored: 64 * 1024 * 1024 }))).toMatch(
      / · TRUNCATED at 64\.0 MiB \(size limit\)$/,
    );
    expect(
      fresh(done({ cacheability: { kind: "volatile", functions: ["now", "random"] } })),
    ).toMatch(/ · not cached \(uses now, random\)$/);
    expect(fresh(done({ cacheability: { kind: "not-select" } }))).toMatch(
      / · not cached \(statement may change session state; cache is now off for this engine\)$/,
    );
    expect(fresh(done({ cacheability: { kind: "cache-off" } }))).toMatch(
      / · not cached \(cache off for this engine\)$/,
    );
    expect(
      fresh(done({ stop: "max-rows", cacheability: { kind: "volatile", functions: ["random"] } }), {
        kind: "requested",
        at: NOW - 100,
      }),
    ).toMatch(
      / · TRUNCATED at 20,000 rows \(row limit\) · not cached \(uses random\) · finished before the cancel took effect$/,
    );
    // A cached result was cacheable when stored; the not-cached suffix is for fresh runs only.
    expect(
      runText({
        s: "done",
        runId: RUN_ID,
        source: "cache",
        m: done({ stop: "max-rows", rowsStored: 100_352 }),
        table,
        page: 0,
        cancel: notRequested,
      }),
    ).toMatch(/ · TRUNCATED at 100,352 rows \(row limit\)$/);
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
    expect(at(2000)).toBe("Running · executing · 4.1 s");
    expect(at(2001)).toBe(
      "Running · executing · 4.1 s · no progress report for 2 s (engine busy in one step, " +
        "e.g. downloading a file or running an earlier statement)",
    );
    expect(at(6400)).toContain("no progress report for 6 s");
  });

  it("notes a silent engine only after NO_REPLY_MS, and offers a restart", () => {
    const at = (elapsed: number) =>
      runLine({ s: "submitted", runId: RUN_ID, at: NOW - elapsed }, NOW);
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
    expect(fmtRows(100_352)).toBe("100,352 rows");
    expect(
      runText({
        s: "done",
        runId: RUN_ID,
        source: "fresh",
        m: done({ rowsStored: 1 }),
        table,
        page: 0,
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
    republishCheck: "on",
    cache: { kind: "on" },
  };
  const known: CacheView = {
    kind: "known",
    stats: { reusableRuns: 0, reusableBytes: 0, asOf: NOW },
    cleared: { kind: "no" },
  };

  it("says why Run is disabled", () => {
    const reason = (engine: EngineView, run: RunView): string => {
      const gate = runGate(engine, run);
      return gate.kind === "open" ? "open" : gate.reason;
    };
    expect(reason(ready, { s: "idle" })).toBe("open");
    expect(reason(engineFixtures[0]?.[1] ?? ready, { s: "idle" })).toBe("engine not ready");
    expect(reason({ s: "lake-changed", lake }, { s: "idle" })).toBe("engine not ready");
    expect(reason({ s: "failed", at: "worker", error: "x" }, { s: "idle" })).toBe(
      "engine not ready",
    );
    expect(reason(ready, { s: "submitted", runId: RUN_ID, at: NOW })).toBe(
      "a query is running — cancel it first",
    );
    expect(reason(ready, runFixtures[3]?.[1] ?? { s: "idle" })).toBe(
      "a query is running — cancel it first",
    );
    expect(reason(ready, runFixtures[8]?.[1] ?? { s: "idle" })).toBe("reading the result…");
    for (const [, view] of runFixtures.filter(([name]) =>
      /^(done|failed|cancelled|rejected|force)/.test(name),
    )) {
      expect(reason(ready, view)).toBe("open");
    }
  });

  it("says why Clear cache is disabled", () => {
    const reason = (engine: EngineView, run: RunView, cache: CacheView): string => {
      const gate = clearCacheGate(engine, run, cache);
      return gate.kind === "open" ? "open" : gate.reason;
    };
    expect(reason(ready, { s: "idle" }, known)).toBe("open");
    expect(reason({ s: "lake-changed", lake }, { s: "idle" }, known)).toBe("engine not ready");
    expect(reason(ready, { s: "submitted", runId: RUN_ID, at: NOW }, known)).toBe(
      "a query is running",
    );
    expect(reason(ready, runFixtures[8]?.[1] ?? { s: "idle" }, known)).toBe("a query is running");
  });
});

describe("cache bar", () => {
  it("counts reusable results", () => {
    const line = (reusableRuns: number, reusableBytes: number): string =>
      cacheLine(
        {
          kind: "known",
          stats: { reusableRuns, reusableBytes, asOf: NOW },
          cleared: { kind: "no" },
        },
        NOW,
      );
    expect(line(0, 0)).toMatch(
      /^Cache: 0 reusable results · 0 B in this browser \(as of \d\d:\d\d:\d\d\)$/,
    );
    expect(line(1, 41_200)).toMatch(/^Cache: 1 reusable result · 41\.2 KB in this browser /);
    expect(line(37, 412_000_000)).toMatch(/^Cache: 37 reusable results · 412 MB in this browser /);
    expect(cacheLine({ kind: "unknown" }, NOW)).not.toBe("");
    expect(
      cacheLine(
        {
          kind: "clearing",
          stats: { reusableRuns: 2, reusableBytes: 10, asOf: NOW },
          since: NOW - 300,
        },
        NOW,
      ),
    ).toMatch(/ · Clearing… 0\.3 s$/);
  });

  it("reports what a clear removed, and what it skipped", () => {
    expect(
      clearedNote({ kind: "yes", removedRuns: 3, removedBytes: 12_000_000, skippedInUse: 0 }),
    ).toBe("Cleared 3 results (12.0 MB)");
    expect(clearedNote({ kind: "yes", removedRuns: 1, removedBytes: 999, skippedInUse: 1 })).toBe(
      "Cleared 1 result (999 B); 1 skipped (in use by another tab)",
    );
  });
});

describe("results footer", () => {
  it("states the rows shown and whether the result is complete", () => {
    expect(resultsFooter(done({ rowsStored: 20_000 }), 20_000, 0)).toBe(
      "Rows 1–1,000 of 20,000 (complete result)",
    );
    expect(resultsFooter(done({ rowsStored: 20_000 }), 20_000, 19)).toBe(
      "Rows 19,001–20,000 of 20,000 (complete result)",
    );
    expect(resultsFooter(done({ rowsStored: 1 }), 1, 0)).toBe("Rows 1–1 of 1 (complete result)");
    expect(resultsFooter(done({ stop: "max-rows", rowsStored: 100_352 }), 100_352, 1)).toBe(
      "Rows 1,001–2,000 of 100,352 stored · TRUNCATED: stopped at the 100,000-row limit; " +
        "the full result was not counted. Add LIMIT or aggregate to see all.",
    );
    expect(resultsFooter(done({ stop: "max-bytes", rowsStored: 5000 }), 5000, 0)).toBe(
      "Rows 1–1,000 of 5,000 stored · TRUNCATED: stopped at the 64 MiB size limit; " +
        "the full result was not counted. Add LIMIT or aggregate to see all.",
    );
    expect(resultsFooter(done({ rowsStored: 0, bytesStored: 100 }), 0, 0)).toBe(
      "0 rows (complete result)",
    );
  });

  it("pages in PAGE_ROWS", () => {
    expect([0, 1, 1000, 1001, 100_352].map(pageCount)).toEqual([1, 1, 1, 2, 101]);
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
