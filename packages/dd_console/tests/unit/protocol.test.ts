import * as v from "valibot";
import { describe, expect, it } from "vitest";
import {
  type Cacheability,
  type CatalogNode,
  type FromWorker,
  type LakeIdentity,
  type RunError,
  type RunManifest,
  type ToWorker,
  arrowsFileName,
  duckdbErrorPrefix,
  errorText,
  FromWorkerSchema,
  keyInput,
  manifestFileName,
  normalizeSql,
  runFile,
  RunManifestSchema,
  sha256Hex,
  ToWorkerSchema,
  workerLockName,
} from "../../src/shared/protocol";

const RUN_ID = "1c2e9a4b-5d6f-4a1b-8c9d-0e1f2a3b4c5d";
const WORKER_ID = "9f8e7d6c-5b4a-4321-8fed-cba987654321";
const KEY = "3fa9c0e1b2d4".padEnd(64, "0");

const lake: LakeIdentity = {
  lakeUrl: "http://localhost:5173/",
  snapshotId: "239",
  snapshotTime: "2026-11-15 18:09:00+00",
  catalogFingerprint: { kind: "on", value: '"9c2000-19a8"|Sat, 15 Nov 2026 18:09:00 GMT|10240000' },
  duckdbVersion: "v2.0.0",
  duckdbSourceId: "abc123",
  wasmPackage: "1.33.1-dev115.0",
};

const base = {
  formatVersion: 5,
  key: KEY,
  runId: RUN_ID,
  workerId: WORKER_ID,
  sqlNormalized: "select 1",
  lake,
  cacheability: { kind: "cacheable" },
  submittedAt: 1_794_770_000_000,
  startedAt: 1_794_770_000_010,
  heartbeatAt: 1_794_770_000_020,
} as const;

const manifests: RunManifest[] = [
  { ...base, state: "running", phase: "waiting", rowsStored: 0, bytesStored: 0 },
  { ...base, state: "running", phase: "streaming", rowsStored: 2048, bytesStored: 41_200 },
  ...([0, 100, 6_023_970] as const).map((rowsStored): RunManifest => ({
    ...base,
    state: "done",
    finishedAt: 1_794_770_001_000,
    totalMs: 90.75,
    firstRowsMs: 70.5,
    rowsStored,
    bytesStored: 41_200 + rowsStored * 270,
  })),
  ...(["waiting", "streaming"] as const).map((phase): RunManifest => ({
    ...base,
    state: "failed",
    finishedAt: 1_794_770_001_000,
    phase,
    error: { kind: "engine", message: "Catalog Error: Table with name nope does not exist!" },
    rowsStored: 0,
    bytesStored: 0,
    quota: { kind: "not-measured" },
  })),
  ...(
    [
      { kind: "engine", message: "x" },
      { kind: "storage-full", message: "QuotaExceededError: x" },
      { kind: "storage", message: "NotFoundError: x" },
      { kind: "removed" },
      { kind: "internal", message: "x" },
    ] satisfies RunError[]
  ).map((error: RunError): RunManifest => ({
    ...base,
    state: "failed",
    finishedAt: 1_794_770_001_000,
    phase: "streaming",
    error,
    rowsStored: 2048,
    bytesStored: 41_200,
    quota:
      error.kind === "storage-full"
        ? { kind: "measured", quotaBytes: 3_000_000, usageBytes: 2_900_000 }
        : { kind: "not-measured" },
  })),
  {
    ...base,
    state: "cancelled",
    finishedAt: 1_794_770_001_000,
    phase: "waiting",
    rowsStored: 0,
    bytesStored: 0,
  },
  {
    ...base,
    state: "cancelled",
    finishedAt: 1_794_770_001_000,
    phase: "streaming",
    rowsStored: 41_000,
    bytesStored: 11_200_000,
  },
  ...(
    [
      { kind: "uncacheable-select", volatile: ["now", "random"], outsideLake: [] },
      { kind: "uncacheable-select", volatile: [], outsideLake: ["read_csv"] },
      { kind: "explain" },
      { kind: "not-select" },
      { kind: "cache-off" },
    ] satisfies Cacheability[]
  ).map((cacheability: Cacheability): RunManifest => ({
    ...base,
    cacheability,
    state: "running",
    phase: "waiting",
    rowsStored: 0,
    bytesStored: 0,
  })),
];

describe("normalizeSql", () => {
  it("trims, strips trailing semicolons and whitespace, and turns CRLF and CR into LF", () => {
    expect(normalizeSql("  select 1;  \r\n")).toBe("select 1");
    expect(normalizeSql("select 1 ; ;\n;\t")).toBe("select 1");
    expect(normalizeSql("select 1;\r\nselect 2;\rselect 3;;")).toBe(
      "select 1;\nselect 2;\nselect 3",
    );
  });

  it("leaves inner whitespace, case and string literals alone", () => {
    expect(normalizeSql("SELECT  'a ;  b'   AS  X")).toBe("SELECT  'a ;  b'   AS  X");
    expect(normalizeSql("select ';'")).toBe("select ';'");
  });

  it("returns an empty string for blank or semicolon-only text", () => {
    expect(normalizeSql("")).toBe("");
    expect(normalizeSql(" \n\t; ;\r\n")).toBe("");
  });

  it("stays fast on long inner runs of blanks", () => {
    const sql = `select 1${" ;".repeat(200_000)}x`;
    const t0 = performance.now();
    expect(normalizeSql(sql)).toBe(sql);
    expect(performance.now() - t0).toBeLessThan(1000);
  });
});

describe("cache key", () => {
  it("is the same for equal inputs, including SQL that differs only at its edges", async () => {
    const a = await sha256Hex(keyInput(lake, "select 1"));
    expect(a).toMatch(/^[0-9a-f]{64}$/);
    expect(await sha256Hex(keyInput({ ...lake }, "\n select 1;\r\n"))).toBe(a);
  });

  it("changes when any input changes", async () => {
    const a = await sha256Hex(keyInput(lake, "select 1"));
    const variants: [LakeIdentity, string][] = [
      [lake, "select 2"],
      [lake, "SELECT 1"],
      [lake, "select  1"],
      [{ ...lake, snapshotId: "240" }, "select 1"],
      // A lake rebuilt by the same pipeline repeats its snapshot ids with other data.
      [{ ...lake, snapshotTime: "2026-11-15 18:09:00.000001+00" }, "select 1"],
      [{ ...lake, catalogFingerprint: { kind: "off" } }, "select 1"],
      [{ ...lake, catalogFingerprint: { kind: "on", value: '"9c2000-19a9"||' } }, "select 1"],
      [{ ...lake, lakeUrl: "https://mallard.fish/" }, "select 1"],
      [{ ...lake, duckdbVersion: "v2.0.1" }, "select 1"],
      [{ ...lake, duckdbSourceId: "def456" }, "select 1"],
      [{ ...lake, wasmPackage: "1.33.1-dev116.0" }, "select 1"],
    ];
    const keys = await Promise.all(variants.map(([l, sql]) => sha256Hex(keyInput(l, sql))));
    expect(new Set([a, ...keys]).size).toBe(variants.length + 1);
  });

  it("hashes like sha256sum", async () => {
    expect(await sha256Hex("abc")).toBe(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    );
    // UTF-8 bytes c3 a9, not UTF-16 code units.
    expect(await sha256Hex("é")).toBe(
      "4a99557e4033c3539de2eb65472017cad5f9557f7a0625a09f1c3f6e2ba69c4c",
    );
  });
});

describe("OPFS names", () => {
  it("names the worker lock and the run files", () => {
    expect(workerLockName(WORKER_ID)).toBe(`lake-console-worker:${WORKER_ID}`);
    expect(manifestFileName(RUN_ID)).toBe(`${RUN_ID}.json`);
    expect(arrowsFileName(RUN_ID)).toBe(`${RUN_ID}.arrows`);
  });

  it("recognises run files by name", () => {
    expect(runFile(`${RUN_ID}.json`)).toEqual({ kind: "manifest", runId: RUN_ID });
    expect(runFile(`${RUN_ID}.arrows`)).toEqual({ kind: "arrows", runId: RUN_ID });
    expect(runFile(`${RUN_ID}.json.crswap`)).toEqual({ kind: "other" });
    expect(runFile("notes.json")).toEqual({ kind: "other" });
    expect(runFile(`${"-".repeat(36)}.json`)).toEqual({ kind: "other" });
  });
});

describe("RunManifestSchema", () => {
  it("accepts every state, phase, error kind and cacheability", () => {
    expect(manifests).toHaveLength(19);
    for (const m of manifests) {
      const parsed = v.safeParse(RunManifestSchema, JSON.parse(JSON.stringify(m)));
      expect(parsed.success, JSON.stringify(m)).toBe(true);
      expect(parsed.output).toEqual(m);
    }
  });

  const done = {
    ...base,
    state: "done",
    finishedAt: 1,
    totalMs: 1,
    firstRowsMs: 1,
    rowsStored: 1,
    bytesStored: 1,
  };
  const without = (field: string): Record<string, unknown> =>
    Object.fromEntries(Object.entries(done).filter(([k]) => k !== field));

  it.each([
    ["a missing base field", without("workerId")],
    ["a missing state field", without("rowsStored")],
    ["a missing nested field", { ...done, lake: { ...lake, snapshotId: undefined } }],
    ["an unknown state", { ...done, state: "paused" }],
    [
      "a format v1 manifest, with the old caps",
      {
        ...done,
        formatVersion: 1,
        limits: { maxRows: 100_000, maxBytes: 67_108_864 },
        stop: "max-rows",
      },
    ],
    [
      "a format v2 manifest, with execute and store times",
      { ...done, formatVersion: 2, executeMs: 1, storeMs: 1 },
    ],
    ["an unknown phase", { ...base, state: "cancelled", finishedAt: 1, phase: "executing" }],
    ["an unknown cacheability", { ...done, cacheability: { kind: "maybe" } }],
    [
      "volatile, the old cacheability",
      { ...done, cacheability: { kind: "volatile", functions: [] } },
    ],
    [
      "an uncacheable SELECT without its outside-lake list",
      { ...done, cacheability: { kind: "uncacheable-select", volatile: ["now"] } },
    ],

    [
      "an unknown error kind",
      {
        ...base,
        state: "failed",
        finishedAt: 1,
        phase: "waiting",
        error: { kind: "oops", message: "x" },
        rowsStored: 0,
        bytesStored: 0,
        quota: { kind: "not-measured" },
      },
    ],
    [
      "a failed manifest that does not say how far storing got",
      {
        ...base,
        state: "failed",
        finishedAt: 1,
        phase: "streaming",
        error: { kind: "storage", message: "x" },
      },
    ],
    [
      "a format v3 manifest, whose lake has no catalog fingerprint",
      { ...done, formatVersion: 3, lake: { ...lake, catalogFingerprint: undefined } },
    ],
    ["another format version", { ...done, formatVersion: 6 }],
    ["a string count", { ...done, rowsStored: "1" }],
    ["a fractional count", { ...done, bytesStored: 1.5 }],
    ["a negative count", { ...done, rowsStored: -1 }],
    ["a non-finite time", { ...done, totalMs: Number.POSITIVE_INFINITY }],
    ["a key that is not 64 hex", { ...done, key: "ABC" }],
    ["a run id that is not a UUID", { ...done, runId: "../../etc" }],
    ["null", null],
    ["an array", [done]],
  ])("rejects %s", (_label, raw) => {
    expect(v.safeParse(RunManifestSchema, raw).success).toBe(false);
  });
});

describe("worker message schemas", () => {
  const catalog: CatalogNode[] = [
    { kind: "schema", name: "main", path: ["main"], children: [] },
    {
      kind: "schema",
      name: "raw",
      path: ["raw"],
      children: [
        {
          kind: "schema",
          name: "bls",
          path: ["raw", "bls"],
          children: [
            {
              kind: "table",
              name: "series",
              path: ["raw", "bls", "series"],
              estimatedRows: "6000000",
              columns: [
                { name: "series_id", type: "VARCHAR", nullable: false },
                { name: "value", type: "DOUBLE", nullable: true },
              ],
            },
          ],
        },
      ],
    },
  ];
  const stats = { reusableRuns: 37, reusableBytes: 412_000_000, asOf: 1_794_770_000_000 };

  const toWorker: ToWorker[] = [
    { type: "start", lakeUrl: "http://localhost:5173/" },
    { type: "submit", runId: RUN_ID, sql: "select 1", cache: "use" },
    { type: "submit", runId: RUN_ID, sql: "", cache: "bypass" },
    { type: "cancel", runId: RUN_ID },
    { type: "clear-cache" },
  ];

  const fromWorker: FromWorker[] = [
    { type: "engine", stage: "loading-engine", at: 1 },
    { type: "engine", stage: "loading-extensions", at: 1 },
    { type: "engine", stage: "attaching-lake", at: 1 },
    { type: "engine", stage: "reading-catalog", at: 1 },
    { type: "engine", stage: "sweeping-cache", at: 1 },
    { type: "engine-progress", unpackedBytes: 12_300_000 },
    {
      type: "ready",
      lake,
      catalog,
      keywords: ["select", "data"],
      quoteWords: ["select"],
      cache: stats,
      bootMs: 4200.5,
    },
    { type: "engine-failed", at: "worker", error: "invalid message: x" },
    { type: "engine-failed", at: "running-query", error: "RuntimeError: unreachable" },
    { type: "engine-failed", at: "attaching-lake", error: "catalog not reachable: 404" },
    { type: "lake-changed" },
    {
      type: "cache-off",
      becauseRunId: RUN_ID,
      cause: { kind: "statement", firstLine: "create temp table t as" },
    },
    { type: "cache-off", becauseRunId: RUN_ID, cause: { kind: "one-of", statements: 3 } },
    { type: "accepted", requestedRunId: RUN_ID, key: KEY, manifestRunId: RUN_ID, source: "fresh" },
    {
      type: "accepted",
      requestedRunId: RUN_ID,
      key: KEY,
      manifestRunId: WORKER_ID,
      source: "cache",
    },
    ...(
      [
        "not-ready",
        "busy",
        "clearing-cache",
        "empty-sql",
        "lake-changed",
        "cancelled-before-start",
      ] as const
    ).map((reason): FromWorker => ({ type: "rejected", requestedRunId: RUN_ID, reason })),
    { type: "run-failed", requestedRunId: RUN_ID, error: { kind: "internal", message: "x" } },
    { type: "cache", stats, cleared: { kind: "no" } },
    {
      type: "cache",
      stats,
      cleared: {
        kind: "yes",
        cachedRuns: 3,
        cachedBytes: 12_000_000,
        otherRuns: 1,
        otherBytes: 5,
        skippedInUse: 1,
      },
    },
  ];

  it("ToWorkerSchema accepts every variant", () => {
    for (const msg of toWorker) {
      expect(v.parse(ToWorkerSchema, structuredClone(msg))).toEqual(msg);
    }
  });

  it("FromWorkerSchema accepts every variant, including a nested catalog", () => {
    for (const msg of fromWorker) {
      expect(v.parse(FromWorkerSchema, structuredClone(msg))).toEqual(msg);
    }
  });

  it.each([
    ["an unknown type", { type: "explode" }],
    ["no type", { lakeUrl: "x" }],
    [
      "submit with an unknown cache mode",
      { type: "submit", runId: RUN_ID, sql: "x", cache: "maybe" },
    ],
    [
      "submit with a run id that is not a UUID",
      { type: "submit", runId: "../x", sql: "x", cache: "use" },
    ],
    ["cancel without a run id", { type: "cancel" }],
    ["a string", "start"],
  ])("ToWorkerSchema rejects %s", (_label, raw) => {
    expect(v.safeParse(ToWorkerSchema, raw).success).toBe(false);
  });

  it.each([
    ["an unknown type", { type: "explode" }],
    ["an unknown stage", { type: "engine", stage: "warming-up", at: 1 }],
    ["an unknown reject reason", { type: "rejected", requestedRunId: RUN_ID, reason: "tired" }],
    [
      "accepted with a bad key",
      {
        type: "accepted",
        requestedRunId: RUN_ID,
        key: "k",
        manifestRunId: RUN_ID,
        source: "fresh",
      },
    ],
    [
      "accepted with an unknown source",
      { type: "accepted", requestedRunId: RUN_ID, key: KEY, manifestRunId: RUN_ID, source: "disk" },
    ],
    [
      "ready with a malformed nested catalog node",
      {
        type: "ready",
        lake,
        catalog: [
          { kind: "schema", name: "raw", path: ["raw"], children: [{ kind: "view", name: "v" }] },
        ],
        keywords: [],
        quoteWords: [],
        cache: stats,
        bootMs: 1,
      },
    ],
    ["cleared yes without counts", { type: "cache", stats, cleared: { kind: "yes" } }],
  ])("FromWorkerSchema rejects %s", (_label, raw) => {
    expect(v.safeParse(FromWorkerSchema, raw).success).toBe(false);
  });
});

describe("errorText", () => {
  it("uses the bare message for a plain Error", () => {
    expect(errorText(new Error("Catalog Error: Table with name nope does not exist!"))).toBe(
      "Catalog Error: Table with name nope does not exist!",
    );
  });

  it("prefixes the name of any other error", () => {
    expect(errorText(new TypeError("x is not a function"))).toBe("TypeError: x is not a function");
    expect(errorText(new DOMException("quota", "QuotaExceededError"))).toBe(
      "QuotaExceededError: quota",
    );
  });

  it("stringifies non-errors", () => {
    expect(errorText("boom")).toBe("boom");
    expect(errorText(42)).toBe("42");
    expect(errorText(undefined)).toBe("undefined");
  });
});

describe("duckdbErrorPrefix", () => {
  it.each([
    ["Catalog Error: Table with name nope does not exist!", "Catalog Error"],
    ["IO Error: Cannot open file", "IO Error"],
    ['Parser Error: syntax error at or near "selec"', "Parser Error"],
    ["Invalid Input Error: x", "Invalid Input Error"],
  ])("finds the prefix of %s", (message, prefix) => {
    expect(duckdbErrorPrefix(message)).toEqual({ kind: "prefix", prefix });
  });

  it.each([
    "query was canceled",
    "Error: plain",
    "catalog error: lower case",
    "Catalog Error without a colon",
    "",
  ])("finds no prefix in %j", (message) => {
    expect(duckdbErrorPrefix(message)).toEqual({ kind: "none" });
  });
});
