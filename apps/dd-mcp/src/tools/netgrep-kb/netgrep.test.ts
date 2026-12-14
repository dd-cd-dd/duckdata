// netgrep itself, without a browser: the repo's docs as the site serves them under kb/ (the
// served-site fixture), searched with ripgrep's regex engine (smart case included) as grep_docs
// searches them.

import { grep } from "@netgrep/netgrep";
import { expect, test } from "vite-plus/test";
import { servedSite } from "../../test/fixtures";

const base = new URL("kb/docs/", await servedSite());

const lines = async (path: string, pattern: string): Promise<string[]> => {
  const found: string[] = [];
  for await (const hit of grep(new URL(path, base).href, pattern))
    found.push(`${String(hit.lineNumber)}:${hit.line}`);
  return found;
};

test("a ripgrep regex finds lines with their numbers", async () => {
  const headings = await lines("README.md", String.raw`^#\s+\S`);
  expect(headings[0]).toMatch(/^1:# /);
});

test("smart case: lowercase ignores case, any uppercase does not", async () => {
  const loose = await lines("README.md", "ducklake");
  const strict = await lines("README.md", "DuckLake");
  expect(loose.length).toBeGreaterThan(0);
  expect(loose.length).toBeGreaterThanOrEqual(strict.length);
});

test("a pattern ripgrep refuses throws from the loop", async () => {
  await expect(lines("README.md", "(unclosed")).rejects.toThrow();
});
