import * as v from "valibot";
import { describe, expect, it } from "vitest";
import {
  duckdbErrorPrefix,
  errorText,
  keyInput,
  type LakeIdentity,
  normalizeSql,
  runFile,
  RunManifestSchema,
  sha256Hex,
} from "../../src/shared/protocol";

const RUN_ID = "1c2e9a4b-5d6f-4a1b-8c9d-0e1f2a3b4c5d";

const lake: LakeIdentity = {
  lakeUrl: "http://localhost:5173/",
  snapshotId: "239",
  snapshotTime: "2026-11-15 18:09:00+00",
  catalogFingerprint: { kind: "on", value: '"9c2000-19a8"|Sat, 15 Nov 2026 18:09:00 GMT|10240000' },
  duckdbVersion: "v2.0.0",
  duckdbSourceId: "abc123",
  wasmPackage: "1.33.1-dev115.0",
};

describe("normalizeSql", () => {
  it("trims, strips trailing semicolons, and turns CRLF and CR into LF, leaving the inside alone", () => {
    expect(
      [
        "  select 1;  \r\n",
        "select 1 ; ;\n;\t",
        "select 1;\r\nselect 2;\rselect 3;;",
        "SELECT  ';'",
        " ; ",
      ].map(normalizeSql),
    ).toEqual(["select 1", "select 1", "select 1;\nselect 2;\nselect 3", "SELECT  ';'", ""]);
  });

  it("stays fast on long inner runs of blanks", () => {
    const sql = `select 1${" ;".repeat(200_000)}x`;
    const t0 = performance.now();
    expect(normalizeSql(sql)).toBe(sql);
    expect(performance.now() - t0).toBeLessThan(1000);
  });
});

describe("cache key", () => {
  it("is stable, and the same for SQL that differs only at its edges", async () => {
    expect(await sha256Hex("é")).toBe(
      "4a99557e4033c3539de2eb65472017cad5f9557f7a0625a09f1c3f6e2ba69c4c",
    );
    expect(await sha256Hex(keyInput(lake, "\n select 1;\r\n"))).toBe(
      await sha256Hex(keyInput(lake, "select 1")),
    );
  });

  it("changes when any input that can change a stored result changes", async () => {
    const variants: [LakeIdentity, string][] = [
      [lake, "select 1"],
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
    expect(new Set(keys).size).toBe(variants.length);
  });
});

it("recognises run files by name alone", () => {
  expect(
    [`${RUN_ID}.json`, `${RUN_ID}.arrows`, `${RUN_ID}.json.crswap`, `${"-".repeat(36)}.json`].map(
      runFile,
    ),
  ).toEqual([
    { kind: "manifest", runId: RUN_ID },
    { kind: "arrows", runId: RUN_ID },
    { kind: "other" },
    { kind: "other" },
  ]);
});

it.each([
  ["a manifest of another format version", { formatVersion: 4 }],
  ["a run id that could escape its directory", { runId: "../../etc" }],
  ["a key that is not 64 lowercase hex", { key: "3FA9".padEnd(64, "0") }],
])("RunManifestSchema rejects %s", (_label, over) => {
  const done = {
    formatVersion: 5,
    key: "3fa9".padEnd(64, "0"),
    runId: RUN_ID,
    workerId: RUN_ID,
    sqlNormalized: "select 1",
    lake,
    cacheability: { kind: "cacheable" },
    submittedAt: 1,
    startedAt: 1,
    heartbeatAt: 1,
    state: "done",
    finishedAt: 1,
    totalMs: 0.5,
    firstRowsMs: 0.5,
    rowsStored: 1,
    bytesStored: 1,
  };
  expect([v.is(RunManifestSchema, done), v.is(RunManifestSchema, { ...done, ...over })]).toEqual([
    true,
    false,
  ]);
});

it("names an error the way DuckDB and the browser do", () => {
  expect(
    [
      new Error("Catalog Error: Table with name nope does not exist!"),
      new DOMException("quota", "QuotaExceededError"),
      "boom",
    ].map(errorText),
  ).toEqual([
    "Catalog Error: Table with name nope does not exist!",
    "QuotaExceededError: quota",
    "boom",
  ]);
  expect(
    [
      "Invalid Input Error: x",
      "query was canceled",
      "Error: plain",
      "catalog error: lower case",
    ].map(duckdbErrorPrefix),
  ).toEqual([
    { kind: "prefix", prefix: "Invalid Input Error" },
    { kind: "none" },
    { kind: "none" },
    { kind: "none" },
  ]);
});
