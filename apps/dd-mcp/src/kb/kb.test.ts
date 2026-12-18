// The knowledge base without a browser: the index the build makes from the repo's real docs/,
// which the site serves under kb/ for the sidebar's ls_docs and grep_docs.

import { readFile, readdir } from "node:fs/promises";
import { join } from "node:path";
import { expect, test } from "vite-plus/test";
import { docsPath } from "../../../dd-docs/src/routes";
import { buildKb } from "./build";

const kb = await buildKb(docsPath);

test("the index lists every .md under docs/ but CLAUDE.md, byte for byte", async () => {
  const onDisk = (await readdir(docsPath, { recursive: true }))
    .filter((path) => path.endsWith(".md") && !path.endsWith("CLAUDE.md"))
    .map((path) => `docs/${path}`)
    .sort();
  expect(kb.index.files.map((file) => file.path)).toEqual(onDisk);
  expect(onDisk.length).toBeGreaterThan(50);
  for (const file of kb.index.files) {
    const disk = await readFile(join(docsPath, file.path.slice("docs/".length)));
    expect(disk.equals(kb.files.get(file.path) ?? new Uint8Array()), file.path).toBe(true);
    expect(file.bytes).toBe(disk.byteLength);
  }
});
