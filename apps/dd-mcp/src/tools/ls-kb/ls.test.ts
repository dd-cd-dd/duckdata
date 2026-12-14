// ls_docs's run against the real kb/index.json as the site serves it (toolContext, no DuckDB),
// checked against GNU ls -p run by bash (globstar on, C locale) over the repo's docs/, with the
// one CLAUDE.md line taken out, as the knowledge base leaves CLAUDE.md out. Where bash or ls is not
// there those comparisons are skipped.

import { execFile } from "node:child_process";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { describe, expect, test } from "vite-plus/test";
import { loadKb } from "../../kb/kb";
import { told } from "../../answer";
import { nextCalls, toolContext } from "../../test/fixtures";
import { ANSWER_CHARS } from "../../answer";
import definition from "./tool";
import tool from "./view";

const repo = fileURLToPath(new URL("../../../../../", import.meta.url));
const context = await toolContext({ lake: false });

const ls = async (operands: string): Promise<string | undefined> => {
  const run = (): Promise<{ stdout: string }> =>
    promisify(execFile)("bash", ["-O", "globstar", "-c", `LC_ALL=C ls -p ${operands} 2>&1`], {
      cwd: repo,
    });
  // ls exits 2 when an operand names nothing, and still lists the rest.
  const { stdout } = await run().catch((error: unknown) => {
    if (error instanceof Error && "stdout" in error && typeof error.stdout === "string") {
      return { stdout: error.stdout };
    }
    return { stdout: "" };
  });
  if (stdout === "") return undefined;
  return stdout
    .split("\n")
    .filter((line) => !/(^|\/)CLAUDE\.md$/.test(line))
    .join("\n")
    .replace(/\n$/, "");
};
const installed = (await ls("docs")) !== undefined;

/** What the agent reads of a call. */
const call = async (args: Record<string, unknown>): Promise<string> => {
  const { kind, text } = await tool.call(args, context);
  nextCalls(text);
  return told(definition.name, kind, text);
};

describe.skipIf(!installed)("the same listing as GNU ls -p", () => {
  // Each case's paths are ls's operands, given to bash as they are, so the shell expands the globs.
  test.each([
    ["docs/*"],
    ["docs/dev"],
    ["docs/sourcing/fred/"],
    ["docs/knowledge-base/bls/*"],
    ["docs/README.md", "docs/sourcing/fred"],
    ["docs/**/README.md"],
    ["docs/sourcing/{bls,fred}"],
    ["docs/knowledge-base/*/[a-f]*"],
    ["docs/nope", "docs/dev"],
    // Directories by a trailing / (headed with it), globstar, ?, a negated class, files out of
    // order, and globs of files beside globs of directories.
    ["docs/"],
    ["docs/*/"],
    ["docs/**/"],
    ["docs/**"],
    ["docs/**/*.md"],
    ["docs/dev/*.md"],
    ["docs/?ev"],
    ["docs/[!d]*"],
    ["docs", "docs/dev/"],
    ["docs/dev/concurrency.md", "docs/dev/ARCHITECTURE.md"],
    ["docs/knowledge-base/*/README.md", "docs/sourcing/*/"],
  ])("%j", async (...paths) => {
    // ls's own lines, with the tool's line on what is there instead of an operand left out.
    const listed = (await call({ paths }))
      .split("\n")
      .filter((line) => !line.includes(" names nothing: "));
    expect(listed.join("\n")).toBe(await ls(paths.join(" ")));
  });

  test("the default is ls docs/*", async () => {
    expect(await call({})).toBe(await ls("docs/*"));
  });
});

test("long lists each file's size, title and page, and leaves directories bare", async () => {
  const text = await call({ paths: ["docs/sourcing/fred"], long: true });
  const { files } = await loadKb(context.site);
  const readme = files.find(({ path }) => path === "docs/sourcing/fred/README.md");
  expect(readme).toBeDefined();
  const lines = text.split("\n");
  expect(lines.some((line) => /^ +datasets\/$/.test(line))).toBe(true);
  const row = lines.find((line) => line.includes(" README.md "));
  expect(row?.trim().split(/ {2,}/)).toEqual([
    String(readme?.bytes),
    "README.md",
    readme?.title,
    "https://docs.mallard.fish/sourcing/fred/",
  ]);
});

test("a glob with no / names a file at any depth, as rg -g reads it", async () => {
  const { files } = await loadKb(context.site);
  const readmes = files.filter(({ path }) => path.endsWith("/README.md")).map(({ path }) => path);
  expect((await call({ paths: ["README.md"] })).split("\n")).toEqual(readmes);
});

test("a docs.mallard.fish page URL is the file it renders from", async () => {
  expect(await call({ paths: ["https://docs.mallard.fish/dev/concurrency/"] })).toBe(
    "docs/dev/concurrency.md",
  );
  expect(
    await call({ paths: ["https://docs.mallard.fish/sourcing/fred/", " docs/README.md"] }),
  ).toBe("docs/README.md\ndocs/sourcing/fred/README.md");
});

test(". is the docs and ./ anchors at the top, as an agent writes them", async () => {
  expect(await call({ paths: ["."] })).toBe(await call({ paths: ["docs"] }));
  expect(await call({ paths: ["./docs/dev"] })).toBe(await call({ paths: ["docs/dev"] }));
  expect(await call({ paths: ["./README.md"] })).toMatch(
    /^ls_docs failed:\nls: cannot access '\.\/README\.md'/,
  );
});

test("operands that name nothing are complained of with what is there, and fail when nothing is listed", async () => {
  expect(await call({ paths: ["docs/sourcing/nope*", "docs/dev/ARCHITECTURE.md"] })).toBe(
    [
      "ls: cannot access 'docs/sourcing/nope*': No such file or directory",
      "docs/sourcing/nope* names nothing: under docs/sourcing are bls/, cfpb/, fanniemae/, ffiec/, fhfa/, fred/.",
      "docs/dev/ARCHITECTURE.md",
    ].join("\n"),
  );
  expect(await call({ paths: ["docs/nope"] })).toBe(
    "ls_docs failed:\nls: cannot access 'docs/nope': No such file or directory\n" +
      "docs/nope names nothing: under docs are README.md, dev/, knowledge-base/, sourcing/.",
  );
  expect(await call({ paths: ["!docs"] })).toMatch(/^ls_docs failed:\nthe glob !docs excludes/);
  expect(await call({ paths: ["docs"], recursive: true })).toMatch(
    /^ls_docs did not run; fix its arguments:\n.*recursive/s,
  );
});

test("a listing longer than one answer is refused with its size, not cut", async () => {
  const paths = Array.from({ length: 2000 }, (_, i) => `docs/no-such-file-${String(i)}.md`);
  const text = await call({ paths: [...paths, "docs"] });
  expect(text).toMatch(
    /^ls_docs failed:\nThe listing is [\d,]+ characters, longer than one answer \(100,000 characters\): list fewer paths/,
  );
  expect(text.length).toBeLessThan(ANSWER_CHARS);
});
