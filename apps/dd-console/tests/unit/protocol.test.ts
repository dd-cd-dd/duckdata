import * as v from "valibot";
import { describe, expect, it } from "vite-plus/test";
import {
  CATALOG_HEAD_BYTES,
  catalogFingerprint,
  chooseLakeUrl,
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
  catalogFingerprint: `${"3f".repeat(32)}|"9c2000-19a8"|Sat, 15 Nov 2026 18:09:00 GMT`,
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
      [{ ...lake, catalogFingerprint: `${"40".repeat(32)}||` }, "select 1"],
      [{ ...lake, lakeUrl: "https://lake.mallard.fish/" }, "select 1"],
      [{ ...lake, duckdbVersion: "v2.0.1" }, "select 1"],
      [{ ...lake, duckdbSourceId: "def456" }, "select 1"],
      [{ ...lake, wasmPackage: "1.33.1-dev116.0" }, "select 1"],
    ];
    const keys = await Promise.all(variants.map(([l, sql]) => sha256Hex(keyInput(l, sql))));
    expect(new Set(keys).size).toBe(variants.length);
  });
});

describe("chooseLakeUrl", () => {
  it.each([
    [
      "the page's own directory when the build names no lake",
      "http://localhost:5173/",
      "",
      "http://localhost:5173/",
    ],
    [
      "the page's directory without its file, query or fragment",
      "http://localhost:5173/console/index.html?x=1#y",
      "",
      "http://localhost:5173/console/",
    ],
    [
      "the lake the build names",
      "https://console.mallard.fish/",
      "https://lake.mallard.fish/",
      "https://lake.mallard.fish/",
    ],
    [
      "?lake= over the page's directory",
      "http://localhost:5173/?lake=http%3A%2F%2F127.0.0.1%3A8843%2F",
      "",
      "http://127.0.0.1:8843/",
    ],
    [
      "?lake= over the lake the build names",
      "https://console.mallard.fish/?lake=https%3A%2F%2Fexample.org%2Flake%2F",
      "https://lake.mallard.fish/",
      "https://example.org/lake/",
    ],
  ])("is %s", (_label, pageUrl, built, lakeUrl) => {
    expect(chooseLakeUrl(pageUrl, built)).toBe(lakeUrl);
  });
});

describe("catalogFingerprint", () => {
  /**
   * The head of a DuckDB file as far as the fingerprint looks: the magic bytes after the 8-byte
   * checksum, and `id` where DuckDB keeps the identifier it gives each file it creates.
   */
  const head = (id: number): Uint8Array<ArrayBuffer> => {
    const bytes = new Uint8Array(CATALOG_HEAD_BYTES);
    bytes.set(new TextEncoder().encode("DUCK"), 8);
    bytes[124] = id;
    return bytes;
  };
  const value = async (
    bytes: Uint8Array<ArrayBuffer>,
    etag: string,
    lastModified: string,
  ): Promise<string> => {
    const fingerprint = await catalogFingerprint(bytes, etag, lastModified);
    return fingerprint.kind === "fingerprint" ? fingerprint.value : fingerprint.kind;
  };

  it("is the hash of the head, then the validators", async () => {
    expect(await value(head(1), '"abc"', "Sat, 15 Nov 2026 18:09:00 GMT")).toBe(
      `${await sha256Hex(head(1))}|"abc"|Sat, 15 Nov 2026 18:09:00 GMT`,
    );
  });

  it("tells two builds apart with no header to go by, as from another origin", async () => {
    expect(await value(head(1), "", "")).toBe(await value(head(1), "", ""));
    expect(await value(head(1), "", "")).not.toBe(await value(head(2), "", ""));
  });

  it("changes with a validator alone, for a file replaced by the same bytes", async () => {
    const seen = await Promise.all([
      value(head(1), "", ""),
      value(head(1), '"a"', ""),
      value(head(1), '"b"', ""),
      value(head(1), '"a"', "Sat, 15 Nov 2026 18:09:00 GMT"),
      value(head(1), '"a"', "Sat, 15 Nov 2026 18:09:01 GMT"),
    ]);
    expect(new Set(seen).size).toBe(seen.length);
  });

  it("refuses bytes that are not the start of a DuckDB file", async () => {
    const page = new Uint8Array(CATALOG_HEAD_BYTES);
    page.set(new TextEncoder().encode("<!doctype html>"));
    expect(
      await Promise.all([
        value(page, "", ""),
        value(head(1).subarray(0, CATALOG_HEAD_BYTES - 1), "", ""),
        value(new Uint8Array(0), "", ""),
      ]),
    ).toEqual(["not-duckdb", "not-duckdb", "not-duckdb"]);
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
  ["a manifest of another format version", { formatVersion: 5 }],
  // Format 5 stored the fingerprint as an object.
  ["a fingerprint that is not text", { lake: { ...lake, catalogFingerprint: { kind: "off" } } }],
  ["a run id that could escape its directory", { runId: "../../etc" }],
  ["a key that is not 64 lowercase hex", { key: "3FA9".padEnd(64, "0") }],
])("RunManifestSchema rejects %s", (_label, over) => {
  const done = {
    formatVersion: 6,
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
