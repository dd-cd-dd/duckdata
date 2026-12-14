// The knowledge base without a browser: the index the build makes from the repo's real docs/, the
// same files served over HTTP and loaded as the view loads them, and the glob both tools take.

import { createServer } from "node:http";
import { mkdtemp, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, beforeAll, describe, expect, test } from "vite-plus/test";
import { docsPath } from "../../../dd-docs/src/routes";
import { buildKb } from "./build";
import {
  KB_LINE_BYTES,
  KbIndex,
  KbPath,
  globMatcher,
  kbFileUrl,
  kbOf,
  kbSelect,
  loadKb,
} from "./kb";

const kb = await buildKb(docsPath);

describe("the index of the repo's docs", () => {
  test("lists every .md under docs/ but CLAUDE.md, byte for byte", async () => {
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

  test("titles each file by a # heading it has, as written", () => {
    for (const file of kb.index.files) {
      const lines = new TextDecoder().decode(kb.files.get(file.path)).split(/\r?\n/);
      expect(lines, file.path).toContain(`# ${file.title}`);
    }
    const lake = kb.index.files.find((file) => file.path === "docs/dev/lake-patterns.md");
    expect(lake?.title).toBe("Lake patterns: DuckLake through `packages/duckdata`");
  });

  test("gives each file the docs.mallard.fish page it renders to", () => {
    const urls = Object.fromEntries(kb.index.files.map((file) => [file.path, file.url]));
    expect(urls["docs/README.md"]).toBe("https://docs.mallard.fish/");
    expect(urls["docs/knowledge-base/bls/README.md"]).toBe(
      "https://docs.mallard.fish/knowledge-base/bls/",
    );
    expect(urls["docs/dev/ARCHITECTURE.md"]).toBe("https://docs.mallard.fish/dev/ARCHITECTURE/");
    expect(urls["docs/knowledge-base/bls/ces/clean_tables.md"]).toBe(
      "https://docs.mallard.fish/knowledge-base/bls/ces/clean_tables/",
    );
  });
});

test("lists the docs the site does, titled by their first # heading outside code, or by route", async () => {
  const dir = await mkdtemp(join(tmpdir(), "dd-mcp-kb-"));
  try {
    await mkdir(join(dir, "a"));
    await mkdir(join(dir, ".drafts"));
    await writeFile(join(dir, "a/fenced.md"), "```sh\n# a comment\n```\n\n# The title ##\n");
    await writeFile(join(dir, "a/README.md"), "Some text, and no heading.\n");
    await writeFile(join(dir, "a/crlf.md"), "# Windows title\r\nText\r\n");
    await writeFile(join(dir, "a/CLAUDE.md"), "# For agents\n");
    await writeFile(join(dir, ".drafts/x.md"), "# Not on the site\n");
    await writeFile(join(dir, "notes.txt"), "# Not markdown\n");
    const { index } = await buildKb(dir);
    expect(index.files).toEqual([
      { path: "docs/a/README.md", bytes: 27, title: "a", url: "https://docs.mallard.fish/a/" },
      {
        path: "docs/a/crlf.md",
        bytes: 23,
        title: "Windows title",
        url: "https://docs.mallard.fish/a/crlf/",
      },
      {
        path: "docs/a/fenced.md",
        bytes: 38,
        title: "The title",
        url: "https://docs.mallard.fish/a/fenced/",
      },
    ]);
  } finally {
    await rm(dir, { recursive: true });
  }
});

test("refuses a line netgrep could not number, naming it", async () => {
  const dir = await mkdtemp(join(tmpdir(), "dd-mcp-kb-"));
  try {
    await writeFile(join(dir, "ok.md"), `# Ok\n${"x".repeat(KB_LINE_BYTES)}\n`);
    expect((await buildKb(dir)).index.files).toHaveLength(1);
    await writeFile(join(dir, "long.md"), `# Long\n\n${"é".repeat(KB_LINE_BYTES / 2)}x\n`);
    await expect(buildKb(dir)).rejects.toThrow(/^docs\/long\.md:3 is over 65536 bytes/);
  } finally {
    await rm(dir, { recursive: true });
  }
});

test("the index refuses what would make a path or URL lie", () => {
  const file = { path: "docs/a.md", bytes: 1, title: "A", url: "https://docs.mallard.fish/a/" };
  expect(KbIndex.safeParse({ files: [file] }).success).toBe(true);
  for (const bad of [
    { ...file, path: "a.md" },
    { ...file, path: "docs/../a.md" },
    { ...file, path: "docs//a.md" },
    { ...file, path: "docs/a.txt" },
    { ...file, bytes: -1 },
    { ...file, bytes: 1.5 },
    { ...file, title: "" },
    { ...file, url: "https://example.com/a/" },
  ]) {
    expect(KbIndex.safeParse({ files: [bad] }).success, JSON.stringify(bad)).toBe(false);
  }
  expect(KbIndex.safeParse({ files: [file, file] }).success).toBe(false);
  expect(KbIndex.safeParse({ files: [{ ...file, path: "docs/b.md" }, file] }).success).toBe(false);
});

describe("served as the site serves it", () => {
  const requests: string[] = [];
  let site = new URL("http://127.0.0.1/");
  const server = createServer((request, response) => {
    const path = decodeURIComponent(new URL(request.url ?? "/", "http://x").pathname).slice(1);
    requests.push(path);
    const body =
      path === "kb/index.json"
        ? new TextEncoder().encode(JSON.stringify(kb.index))
        : path === "broken/kb/index.json"
          ? new TextEncoder().encode(JSON.stringify({ files: [{ path: "a.md" }] }))
          : path === "html/kb/index.json"
            ? new TextEncoder().encode("<!doctype html>")
            : kb.files.get(path.slice("kb/".length));
    if (body) response.end(body);
    else response.writeHead(404).end();
  });
  beforeAll(async () => {
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const address = server.address();
    site = new URL(
      `http://127.0.0.1:${String(typeof address === "object" && address ? address.port : 0)}/`,
    );
  });
  afterAll(() => {
    server.close();
  });

  test("loads and checks the index once per site, and each file reads back as listed", async () => {
    const index = await loadKb(site);
    expect(index).toEqual(kbOf(kb.index));
    expect(await loadKb(site)).toBe(index);
    expect(requests.filter((path) => path === "kb/index.json")).toHaveLength(1);
    for (const file of index.files) {
      const body = new Uint8Array(await (await fetch(kbFileUrl(site, file.path))).arrayBuffer());
      expect(body.byteLength).toBe(file.bytes);
    }
  });

  test("says what went wrong, and tries again next time", async () => {
    const missing = new URL("missing/", site);
    await expect(loadKb(missing)).rejects.toThrow(/missing\/kb\/index\.json answered 404/);
    await expect(loadKb(missing)).rejects.toThrow(/answered 404/);
    expect(requests.filter((path) => path === "missing/kb/index.json")).toHaveLength(2);
    await expect(loadKb(new URL("broken/", site))).rejects.toThrow(/is not one:[^]*path/);
    await expect(loadKb(new URL("html/", site))).rejects.toThrow(
      /html\/kb\/index\.json is not JSON \(SyntaxError/,
    );
    // Nothing listens on a port just closed: the fetch itself fails, as a blocked one does.
    const closed = createServer();
    await new Promise<void>((resolve) => closed.listen(0, "127.0.0.1", resolve));
    const address = closed.address();
    const gone = `http://127.0.0.1:${String(typeof address === "object" && address ? address.port : 0)}`;
    await new Promise((resolve) => closed.close(resolve));
    await expect(loadKb(new URL(`${gone}/`))).rejects.toThrow(
      `the knowledge base's index ${gone}/kb/index.json could not be fetched (TypeError: fetch failed); the view may be blocked from ${gone}`,
    );
  });
});

test("kbFileUrl keeps a path under kb/, as only a checked path gets one", () => {
  const site = new URL("https://mcp.example/");
  expect(kbFileUrl(site, KbPath.parse("docs/a b/c#d.md")).href).toBe(
    "https://mcp.example/kb/docs/a%20b/c%23d.md",
  );
  for (const path of ["docs/../../lake/catalog.duckdb", "docs/../lake.md", "docs/./a.md"]) {
    expect(KbPath.safeParse(path).success, path).toBe(false);
  }
});

test("globs read as ripgrep's -g reads them", () => {
  const paths = kb.index.files.map((file) => file.path);
  const select = (glob: string): string[] =>
    paths.filter((path) => globMatcher(glob)(path, "file"));
  // Each as rg 13 selects with `rg -l -g <glob> . docs` over this docs/.
  expect(select("docs/*")).toEqual(["docs/README.md"]);
  expect(select("docs/**")).toEqual(paths);
  expect(select("**")).toEqual(paths);
  expect(select("*.md")).toEqual(paths);
  expect(select("docs/README.md")).toEqual(["docs/README.md"]);
  expect(select("/docs/README.md")).toEqual(["docs/README.md"]);
  expect(select("README.md")).toEqual(paths.filter((path) => path.endsWith("/README.md")));
  expect(select("README.md")).toContain("docs/knowledge-base/bls/ces/README.md");
  expect(select("**/README.md")).toEqual(select("README.md"));
  expect(select("docs/**/README.md")).toEqual(select("README.md"));
  for (const glob of ["docs/dev", "docs/dev/", "dev", "knowledge-base/**", "dev/*.md"]) {
    expect(select(glob), glob).toEqual([]);
  }
  expect(select("docs/knowledge-base/{bls,fred}/*/README.md")).toEqual([
    "docs/knowledge-base/bls/ces/README.md",
    "docs/knowledge-base/bls/oews/README.md",
    "docs/knowledge-base/bls/qcew/README.md",
    "docs/knowledge-base/bls/sae/README.md",
    "docs/knowledge-base/fred/catalog/README.md",
    "docs/knowledge-base/fred/series/README.md",
  ]);
  expect(select("docs/dev/[A-Z]*.md")).toEqual(["docs/dev/ARCHITECTURE.md"]);
  expect(select("docs/dev/[!A-Z]*-patterns.md").length).toBe(4);
  expect(select("docs/dev/c?ncurrency.md")).toEqual(["docs/dev/concurrency.md"]);
  expect(select("docs/*/*.md").every((path) => path.split("/").length === 3)).toBe(true);

  const match = (glob: string, path: string, kind: "file" | "dir"): boolean =>
    globMatcher(glob)(path, kind);
  expect(match("docs/*", "docs/dev", "dir")).toBe(true);
  expect(match("docs/dev/", "docs/dev", "dir")).toBe(true);
  expect(match("bls/", "docs/knowledge-base/bls", "dir")).toBe(true);
  expect(match("bls/", "docs/bls", "file")).toBe(false);
  expect(match("docs/a+b(c).md", "docs/a+b(c).md", "file")).toBe(true);
  expect(match("docs/a+b.md", "docs/aab.md", "file")).toBe(false);
  expect(match("docs/a*.md", "docs/a/b.md", "file")).toBe(false);
  expect(match("docs/a?b.md", "docs/a/b.md", "file")).toBe(false);
  expect(match("docs/a[/]b.md", "docs/a/b.md", "file")).toBe(false);
  expect(match("docs/a[!x]b.md", "docs/a/b.md", "file")).toBe(false);
  expect(match("docs/\\*.md", "docs/*.md", "file")).toBe(true);
  expect(match("docs/\\*.md", "docs/a.md", "file")).toBe(false);
  expect(match("docs/[]]x.md", "docs/]x.md", "file")).toBe(true);
  expect(match("docs/a**b.md", "docs/a/b.md", "file")).toBe(false);
  expect(match("docs/a**b.md", "docs/axyb.md", "file")).toBe(true);
  expect(match("docs/a,b.md", "docs/a,b.md", "file")).toBe(true);
  expect(match("docs/README.md", "docs/readme.md", "file")).toBe(false);
  // What rg refuses, it refuses too, with the reason.
  expect(() => globMatcher("docs/{a,b")).toThrow(/unclosed \{/);
  expect(() => globMatcher("docs/[x.md")).toThrow(/unclosed \[/);
  expect(() => globMatcher("docs/{a,{b,c}d}.md")).toThrow(/nests a \{/);
  expect(() => globMatcher("!**/CLAUDE.md")).toThrow(/excludes/);
});

test("a path or glob selects files as rg's path arguments do", () => {
  const all = kb.index.files.map((file) => file.path);
  const select = (glob: string): string[] =>
    kbSelect(kbOf(kb.index), glob).map((file) => file.path);
  const dev = all.filter((path) => path.startsWith("docs/dev/"));
  expect(dev.length).toBeGreaterThan(3);
  expect(select("docs/dev")).toEqual(dev);
  expect(select("docs/dev/")).toEqual(dev);
  expect(select("docs")).toEqual(all);
  expect(select("docs/*")).toEqual(all);
  expect(select("docs/dev/ARCHITECTURE.md")).toEqual(["docs/dev/ARCHITECTURE.md"]);
  expect(select("bls")).toEqual(all.filter((path) => path.includes("/bls/")));
  expect(select("docs/nothing")).toEqual([]);
});

test("the directories are every proper prefix of a path", () => {
  const files = KbIndex.parse({
    files: ["docs/README.md", "docs/a/b/c.md", "docs/d/e.md"].map((path) => ({
      path,
      bytes: 1,
      title: "T",
      url: "https://docs.mallard.fish/",
    })),
  });
  expect(kbOf(files).dirs).toEqual(["docs", "docs/a", "docs/a/b", "docs/d"]);
});
