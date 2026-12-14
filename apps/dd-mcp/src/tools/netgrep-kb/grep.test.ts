// grep_docs's run against the real kb/ as the site serves it (toolContext, no DuckDB), checked
// against what real ripgrep prints over the repo's docs/ with the same flags. rg is run with
// --sort path -n -H --no-heading (the form the tool prints) and with CLAUDE.md left out, as the
// knowledge base leaves it out. `RG` names the binary (default `rg` on the PATH). netgrep's regex
// crate is the one rg 14 uses, so the cases whose syntax rg 13 does not know (\<, \b{start}, (?<n>),
// \A and \z) run only against rg 14 or later; where rg is not installed every comparison is skipped
// and the rest still run.

import { execFile } from "node:child_process";
import { createServer } from "node:http";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { describe, expect, test } from "vite-plus/test";
import { z } from "zod";
import { told } from "../../answer";
import { nextCalls, toolContext } from "../../test/fixtures";
import { type ToolContext } from "../../view/tool";
import { ANSWER_CHARS } from "../../answer";
import definition from "./tool";
import tool from "./view";

const repo = fileURLToPath(new URL("../../../../../", import.meta.url));
const context = await toolContext({ lake: false });
const RG = process.env["RG"] ?? "rg";

const quote = (arg: string): string => `'${arg.replaceAll("'", `'\\''`)}'`;

/**
 * rg's stdout over the repo's docs (exit 1, nothing matched, is ""), or its stderr as a refusal;
 * undefined where there is no rg. Run by bash with globstar in the C locale, so `operands` may be
 * globs the shell expands (in code-point order, as the index is sorted) before rg sees them.
 */
const rg = async (
  args: readonly string[],
  operands = "",
): Promise<{ out: string } | { error: string } | undefined> => {
  const flags = ["--sort", "path", "-n", "-H", "--no-heading", "--color", "never"];
  const command = `${[RG, ...flags, ...args].map(quote).join(" ")} ${operands} -g '!CLAUDE.md'`;
  try {
    const { stdout } = await promisify(execFile)("bash", ["-O", "globstar", "-c", command], {
      cwd: repo,
      env: { ...process.env, LC_ALL: "C" },
      maxBuffer: 64 * 1024 * 1024,
    });
    return { out: stdout.replace(/\n$/, "") };
  } catch (error) {
    if (!(error instanceof Error && "code" in error)) throw error;
    if (error.code === 127) return undefined;
    if (error.code === 1) return { out: "" };
    if (error.code === 2 && "stderr" in error && typeof error.stderr === "string") {
      return { error: error.stderr };
    }
    throw error;
  }
};
/** rg's output, which a comparison needs: a refusal or a missing rg fails the test. */
const rgOut = async (args: readonly string[], operands = ""): Promise<string> => {
  const result = await rg(args, operands);
  if (result === undefined || "error" in result) {
    throw new Error(`${RG} ${args.join(" ")}: ${result ? result.error : "not installed"}`);
  }
  return result.out;
};
const version = await rg(["--version"]);
const major = version && "out" in version ? Number(/ripgrep (\d+)/.exec(version.out)?.[1]) : 0;
if (major < 14) {
  process.stderr.write(
    `${RG} is ${major === 0 ? "not installed" : `ripgrep ${String(major)}`}: grep_docs's comparisons with rg 14 are skipped. Set RG to an rg 14 binary to run them.\n`,
  );
}

type Input = z.input<typeof definition.input>;
/** The rg flags for a call whose paths are plain paths (no globs), as rg takes them. */
const flagsOf = (input: Input): string[] => {
  const context = (flag: string, lines: number | undefined): string[] =>
    lines === undefined ? [] : [flag, String(lines)];
  return [
    ...{ smart: ["-S"], sensitive: ["-s"], insensitive: ["-i"] }[input.case ?? "smart"],
    ...(input.fixed_strings ? ["-F"] : []),
    ...(input.word_regexp ? ["-w"] : []),
    ...(input.max_count === undefined ? [] : ["-m", String(input.max_count)]),
    ...context("-C", input.context),
    ...context("-B", input.before_context),
    ...context("-A", input.after_context),
    ...{
      lines: [],
      only_matching: ["-o"],
      files_with_matches: ["-l"],
      files_without_match: ["--files-without-match"],
      count: ["-c"],
    }[input.output ?? "lines"],
    "-e",
    input.pattern,
    ...(input.paths ?? ["docs"]),
  ];
};

/** What the agent reads of a call. */
const call = async (args: Record<string, unknown>, on: ToolContext = context): Promise<string> => {
  const { kind, text } = await tool.call(args, on);
  nextCalls(text);
  return told(definition.name, kind, text);
};

/**
 * Every page of a call's output, following each page's own Next call, without the notes, joined
 * as one output.
 */
const pages = async (args: Input): Promise<string> => {
  const out: string[] = [];
  for (let asked: Record<string, unknown> = { ...args }; ;) {
    const text = await call(asked);
    expect(text.length).toBeLessThanOrEqual(ANSWER_CHARS);
    const paged =
      /^Lines [\d,]+–([\d,]+) of [\d,]+ fit in one answer \(100,000 characters\)\. Narrow it [^\n]*\nNext: grep_docs (\{.*\})\n\n/.exec(
        text,
      );
    if (paged === null) {
      out.push(text.replace(/^Lines [\d,]+–[\d,]+ of [\d,]+, the last\.\n\n/, ""));
      return out.join("\n");
    }
    asked = z.record(z.string(), z.unknown()).parse(JSON.parse(paged[2] ?? ""));
    expect(asked["offset"]).toBe(Number((paged[1] ?? "").replaceAll(",", "")));
    out.push(text.slice(paged[0].length));
  }
};

/**
 * Searches an agent writes, run as the tool and as rg with the same flags. Each case is one an
 * agent reading these docs would plausibly type: names and identifiers, SQL and URLs, markdown
 * structure (headings, tables, links, fences), non-ASCII text (UTF-16 offsets for -o), and every
 * flag the tool takes, alone and together.
 */
const corpus: readonly Input[] = [
  { pattern: "DuckLake" },
  { pattern: "ducklake", paths: ["docs/dev"] },
  { pattern: "ducklake", case: "sensitive", paths: ["docs/dev"] },
  { pattern: "DUCKLAKE", case: "insensitive", paths: ["docs/dev"] },
  { pattern: "county_quarterly" },
  { pattern: "estimated_size|duckdb_tables|duckdb_columns" },
  { pattern: String.raw`lake\.\w+\.\w+`, output: "only_matching" },
  { pattern: String.raw`\bQCEW\b`, output: "count" },
  { pattern: String.raw`\d{4}-\d{2}-\d{2}`, paths: ["docs/sourcing"] },
  { pattern: "seasonal(ly)? adjust" },
  { pattern: "SELECT .* FROM", case: "insensitive", paths: ["docs/dev"] },
  { pattern: "^#{1,3} ", paths: ["docs/knowledge-base"] },
  { pattern: String.raw`https?://[^\s)>\]]+`, output: "only_matching" },
  { pattern: String.raw`\[([^\]]+)\]\(([^)]+)\)`, output: "only_matching", paths: ["docs/dev"] },
  { pattern: String.raw`^\|.*\|$`, output: "count" },
  { pattern: String.raw`^\s*$`, output: "count", paths: ["docs/dev"] },
  { pattern: String.raw`\.$`, output: "count", paths: ["docs/sourcing"] },
  { pattern: String.raw`[^\x00-\x7F]+`, output: "only_matching" },
  { pattern: "—|–", output: "count" },
  { pattern: "[[:upper:]]{4,}", output: "only_matching", paths: ["docs/dev"] },
  { pattern: String.raw`\p{Lu}{5,}`, paths: ["docs/dev/ARCHITECTURE.md"] },
  { pattern: "[a-z&&[^aeiou]]{6}", output: "only_matching", paths: ["docs/dev"] },
  { pattern: String.raw`(?x) duck \s* lake`, output: "count" },
  { pattern: "(?i)Attach", output: "count" },
  { pattern: String.raw`(?P<year>\d{4})-\d{2}`, output: "only_matching", paths: ["docs/dev"] },
  { pattern: "```sql", fixed_strings: true, output: "count" },
  { pattern: "data.bls", fixed_strings: true },
  { pattern: "(", fixed_strings: true, paths: ["docs/dev"] },
  { pattern: "data.bls", fixed_strings: true, word_regexp: true, output: "only_matching" },
  { pattern: "lake", word_regexp: true, paths: ["docs/dev"] },
  { pattern: "lake", word_regexp: true, output: "only_matching", paths: ["docs/dev"] },
  { pattern: "CES|QCEW|OEWS", word_regexp: true, output: "files_with_matches" },
  { pattern: "DuckLake", context: 2, paths: ["docs/dev"] },
  { pattern: "^## ", before_context: 3, after_context: 1, paths: ["docs/knowledge-base"] },
  // -A in place of -C's lines after (the match is on line 1, so rg 13 agrees).
  { pattern: "Concurrency", context: 3, after_context: 1, paths: ["docs/dev/concurrency.md"] },
  { pattern: "ATTACH", context: 5, max_count: 1 },
  { pattern: String.raw`Duck\w+`, output: "only_matching", context: 1, paths: ["docs/dev"] },
  { pattern: String.raw`Duck[A-Z]\w+`, output: "only_matching" },
  { pattern: "QCEW", output: "files_with_matches" },
  { pattern: "QCEW", output: "files_without_match" },
  { pattern: "QCEW", output: "count" },
  // Context does not apply to paths or counts.
  { pattern: "DuckLake", output: "files_with_matches", context: 2, paths: ["docs/dev"] },
  { pattern: "DuckLake", output: "count", after_context: 2, paths: ["docs/dev"] },
  // -o prints empty matches too (but see README.md: netgrep drops one at a line's end).
  { pattern: "^", output: "only_matching", paths: ["docs/dev/concurrency.md"] },
  // -m: per file, a later match inside the kept matches' context printed as a match.
  { pattern: "DuckLake", max_count: 1 },
  { pattern: "DuckLake", max_count: 2, output: "count" },
  { pattern: "DuckLake", max_count: 1, context: 3, paths: ["docs/dev"] },
  { pattern: String.raw`Duck\w+`, max_count: 1, output: "only_matching", paths: ["docs/dev"] },
  // Edges of the flags: -F of a backslash and of a dash, -w around non-word characters, an inline
  // (?i) under -s, -A alone, -B with -m, -m with paths, a context wider than any file.
  { pattern: "\\", fixed_strings: true, output: "count" },
  { pattern: "-", fixed_strings: true, output: "count", paths: ["docs/dev"] },
  { pattern: "--", fixed_strings: true, word_regexp: true, output: "count" },
  { pattern: "#", fixed_strings: true, word_regexp: true, output: "count" },
  { pattern: "(?i)duck", case: "sensitive", output: "count" },
  { pattern: String.raw`\Bduck`, output: "only_matching" },
  { pattern: "lake", after_context: 4, paths: ["docs/dev"] },
  { pattern: "lake", before_context: 2, max_count: 3, paths: ["docs/dev"] },
  { pattern: "QCEW", max_count: 1, output: "files_without_match" },
  { pattern: "ATTACH", context: 1000, paths: ["docs/dev"] },
  // A whole file, read with ^; and paths in the order given, not sorted.
  { pattern: "^", paths: ["docs/dev/concurrency.md"] },
  { pattern: "^# ", paths: ["docs/sourcing", "docs/dev", "docs/README.md"] },
];

/**
 * Syntax rg 13 refuses or reads otherwise, and netgrep's regex crate reads as rg 14 does; and -B
 * with -C, which rg 14 reads as each side its own (rg 13 lets the last flag set both).
 */
const since14: readonly Input[] = [
  { pattern: "DuckLake", context: 2, before_context: 0, paths: ["docs/dev"] },
  { pattern: String.raw`\<lake\>`, output: "count" },
  { pattern: String.raw`\b{start}lake`, output: "only_matching", paths: ["docs/dev"] },
  { pattern: String.raw`(?<year>\d{4})-\d{2}`, output: "only_matching", paths: ["docs/dev"] },
  { pattern: String.raw`\A#`, output: "count", paths: ["docs/dev"] },
  { pattern: String.raw`\.\z`, output: "count", paths: ["docs/dev"] },
];

describe.skipIf(major === 0)(`the same output as ripgrep ${String(major)}`, () => {
  const same = async (
    input: Input,
    args: readonly string[] = flagsOf(input),
    operands = "",
  ): Promise<void> => {
    const expected = await rgOut(args, operands);
    expect(expected).not.toBe("");
    expect(await pages(input)).toBe(expected);
  };
  test.each(corpus)("%j", (input) => same(input));
  test.runIf(major >= 14).each(since14)("%j", (input) => same(input));

  // Paths that are globs. One with a / is what the shell would expand before rg saw it; one
  // without is rg's -g, a name at any depth.
  test.each([
    [["docs/*/*/README.md", "docs/README.md"], "^# "],
    [["docs/sourcing/{bls,fred}", "docs/knowledge-base/**/README.md"], "BLS"],
    [["docs/knowledge-base/*/*/[a-f]*.md"], "quarterly"],
  ])("%j", (paths, pattern) => same({ pattern, paths }, ["-S", "-e", pattern], paths.join(" ")));
  test.each([
    [{ pattern: "^# ", paths: ["README.md"] }, ["-S", "^# ", "-g", "README.md", "docs"]],
    [{ pattern: "QCEW", output: "count", paths: ["*.md"] }, ["-c", "QCEW", "-g", "*.md", "docs"]],
  ] as const)("%j", (input, args) => same({ ...input, paths: [...input.paths] }, args));

  // A file several paths name is searched once, where rg searches it for each: the same output
  // as rg over the paths without the overlap.
  test.each([
    [["docs/dev", "docs/dev/concurrency.md", "docs/README.md"], "docs/dev docs/README.md"],
    [["docs/**/*qcew*"], "docs/knowledge-base/bls/qcew"],
  ])("%j is searched as %s", (paths, operands) =>
    same({ pattern: "^#", paths }, ["-S", "-e", "^#"], operands),
  );

  test("output past one answer comes in pages of whole lines that add up to rg's", async () => {
    expect(await call({ pattern: "the" })).toMatch(
      /^Lines 1–[\d,]+ of [\d,]+ fit in one answer \(100,000 characters\)\. Narrow it \(fewer paths, max_count, or output "count"\), or read on:\nNext: grep_docs \{"pattern":"the","offset":\d+\}\n\n/,
    );
    await same({ pattern: "the" });
  });

  // A pattern the engine refuses fails with rg's own message (rg 14's, which wraps the pattern
  // in (?:…) as netgrep does), and a hint where rg would offer a flag this tool does not have.
  test.runIf(major >= 14).each([
    ["(?=x)", /no look-around or backreferences \(rg's --pcre2\)/],
    [String.raw`(a)\1`, /no look-around or backreferences/],
    ["(unclosed", /^$/],
    ["a{,3}", /^$/],
    [String.raw`\Qa.b\E`, /^$/],
    // (?x) makes # a comment to the end, which swallows the ) rg and netgrep both wrap it in.
    [String.raw`(?x) duck lake  # a comment`, /^$/],
    [String.raw`a\nb`, /no multiline mode \(-U\)/],
  ])("%s is refused as rg 14 refuses it", async (pattern, hint) => {
    const refused = await rg(["-S", "-e", pattern, "docs"]);
    const message =
      refused && "error" in refused
        ? refused.error
            .replace(/^rg: /, "")
            .replace(/\n\nConsider enabling [^]*$/, "")
            .trimEnd()
        : "rg did not refuse it";
    const text = await call({ pattern });
    expect(text.startsWith(`grep_docs failed:\n${message}`)).toBe(true);
    expect(text.slice(`grep_docs failed:\n${message}`.length).trim()).toMatch(hint);
  });
});

test("a refusal rg would answer with a flag says this tool has none, and what to do", async () => {
  for (const pattern of ["(?=x)", "(?<!x)y", String.raw`(a)\1`]) {
    expect(await call({ pattern })).toMatch(
      /^grep_docs failed:\nregex parse error:[^]*\n\ngrep_docs has no look-around or backreferences \(rg's --pcre2\): match more/,
    );
  }
  expect(await call({ pattern: String.raw`a\nb` })).toMatch(
    /^grep_docs failed:\n[^]*literal "\\n" is not allowed[^]*\n\ngrep_docs has no multiline mode \(-U\)/,
  );
  expect(await call({ pattern: "(unclosed" })).not.toMatch(/grep_docs has no/);
});

test(". and ./ are where the docs start, as an agent writes them", async () => {
  const args = { pattern: "^# ", output: "count" };
  expect(await call({ ...args, paths: ["."] })).toBe(await call(args));
  expect(await call({ ...args, paths: ["./"] })).toBe(await call(args));
  expect(await call({ ...args, paths: ["./docs/dev"] })).toBe(
    await call({ ...args, paths: ["docs/dev"] }),
  );
  // ./ anchors at the top, so ./README.md is the repo's own, which the docs have not.
  expect(await call({ ...args, paths: ["./README.md"] })).toMatch(
    /^grep_docs failed:\nrg: \.\/README\.md: No such/,
  );
});

test("a path that selects nothing is named as rg names it, with what is there, and the rest is searched", async () => {
  const text = await call({ pattern: "^# ", paths: ["docs/nope", "docs/README.md"] });
  expect(text).toMatch(
    /^rg: docs\/nope: No such file or directory \(os error 2\)\ndocs\/nope names nothing: under docs are README\.md, dev\/, knowledge-base\/, sourcing\/\.\n\ndocs\/README\.md:1:# /,
  );
  expect(await call({ pattern: "x", paths: ["docs/knowledge-base/bls/qcw"] })).toMatch(
    /^grep_docs failed:\nrg: docs\/knowledge-base\/bls\/qcw: No such file or directory \(os error 2\)\ndocs\/knowledge-base\/bls\/qcw names nothing: under docs\/knowledge-base\/bls are [^\n]*\bqcew\/[^\n]*\.$/,
  );
});

test("a docs.mallard.fish page URL is the file it renders from", async () => {
  const args = { pattern: "^# ", output: "count" };
  const file = await call({ ...args, paths: ["docs/dev/concurrency.md"] });
  expect(file).toMatch(/^docs\/dev\/concurrency\.md:1$/);
  for (const url of [
    "https://docs.mallard.fish/dev/concurrency/",
    "https://docs.mallard.fish/dev/concurrency",
    "https://docs.mallard.fish/dev/concurrency/#locks",
  ]) {
    expect(await call({ ...args, paths: [url] })).toBe(file);
  }
  expect(await call({ ...args, paths: [" docs/dev/concurrency.md "] })).toBe(file);
});

test("nothing matching, an offset past the end, and a refused pattern or flag are answers", async () => {
  expect(await call({ pattern: "zzqqxx", paths: ["docs/dev"] })).toBe(
    "Nothing matches in the 6 files searched.",
  );
  expect(await call({ pattern: "DuckLake", paths: ["docs/dev"], offset: 100000 })).toMatch(
    /^offset 100,000 is past the end: the output has \d+ lines\.$/,
  );
  expect(await call({ pattern: "(unclosed" })).toMatch(
    /^grep_docs failed:\nregex parse error:\n.*unclosed group/s,
  );
  expect(await call({ pattern: "x", multiline: true })).toMatch(
    /^grep_docs did not run; fix its arguments:\n.*multiline/s,
  );
});

test("a file the site does not serve as its index lists it is named, not searched", async () => {
  // A site whose index lists two files: one answers 404 with a page (a deployment that dropped it
  // while this view kept the old index), and one whose connection is cut.
  const server = createServer((request, response) => {
    if (request.url === "/kb/index.json") {
      const file = (name: string) => ({
        path: `docs/${name}.md`,
        bytes: 6,
        title: name,
        url: `https://docs.mallard.fish/${name}/`,
      });
      response.end(JSON.stringify({ files: [file("cut"), file("gone")] }));
    } else if (request.url === "/kb/docs/gone.md") {
      response.writeHead(404).end("<html>Not found, try the home page</html>");
    } else request.socket.destroy();
  });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  const address = server.address();
  if (address === null || typeof address === "string") throw new Error("no port");
  const site = new URL(`http://127.0.0.1:${String(address.port)}/`);
  try {
    expect(await call({ pattern: "found", paths: ["docs/gone.md"] }, { ...context, site })).toMatch(
      /^grep_docs failed:\ndocs\/gone\.md: http:\S+\/kb\/docs\/gone\.md sent 41 bytes where the index lists 6\. The docs were published again/,
    );
    expect(await call({ pattern: "x", paths: ["docs/cut.md"] }, { ...context, site })).toMatch(
      /^grep_docs failed:\ndocs\/cut\.md could not be fetched from http:\S+\/kb\/docs\/cut\.md, or the search engine \(a \.wasm under http:\S+\/assets\/\) could not load \([^]*\)\. Calling the server's grep_docs opens a new view/,
    );
  } finally {
    server.close();
  }
});

test("progress reaches 100 and the view gets the page with its files", async () => {
  const fresh = await toolContext({ lake: false });
  const outcome = await tool.call({ pattern: "DuckLake", paths: ["docs/dev"] }, fresh);
  expect(outcome.kind).toBe("answered");
  expect(fresh.percents.at(-1)).toBe(100);
});
