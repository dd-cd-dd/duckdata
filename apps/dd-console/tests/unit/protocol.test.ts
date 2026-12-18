// The result cache's key: the same for the same SQL on the same lake and engine, and different
// whenever anything that could change a stored result changes.

import { expect, it } from "vite-plus/test";
import { keyInput, type LakeIdentity, sha256Hex } from "../../src/shared/protocol";

const lake: LakeIdentity = {
  lakeUrl: "http://localhost:5173/",
  snapshotId: "239",
  snapshotTime: "2026-11-15 18:09:00+00",
  catalogFingerprint: `${"3f".repeat(32)}|"9c2000-19a8"|Sat, 15 Nov 2026 18:09:00 GMT`,
  duckdbVersion: "v2.0.0",
  duckdbSourceId: "abc123",
  wasmPackage: "1.33.1-dev115.0",
};

it("the cache key is stable, and the same for SQL that differs only at its edges", async () => {
  expect(await sha256Hex("é")).toBe(
    "4a99557e4033c3539de2eb65472017cad5f9557f7a0625a09f1c3f6e2ba69c4c",
  );
  expect(await sha256Hex(keyInput(lake, "\n select 1;\r\n"))).toBe(
    await sha256Hex(keyInput(lake, "select 1")),
  );
});

it("the cache key changes when any input that can change a stored result changes", async () => {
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
