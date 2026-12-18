// grep_docs against the real docs (https://mcp.mallard.fish/kb/): what the model reads for the
// searches it is told to make, that a long answer comes in pages that add up, and that the View
// is given the same lines the model reads.

import { expect, test } from "vite-plus/test";
import { DEFINITIONS } from "./definitions";
import grep from "./tools/grep_docs";

/** What the model reads, as calls.svelte.ts answers it (a thrown error is an error result). */
const search = async (args: unknown): Promise<{ text: string; isError: boolean }> => {
  const context = {
    query: () => Promise.reject(new Error("grep_docs runs no SQL")),
    signal: new AbortController().signal,
    call: () => Promise.reject(new Error("grep_docs calls no tool")),
  };
  return grep.call(args, context).then(
    ({ text, isError }) => ({ text, isError }),
    (error: unknown) => ({ text: String(error), isError: true }),
  );
};

test("matching lines are path:N:text, sorted by path", async () => {
  const { text, isError } = await search({ pattern: "^# ", paths: ["docs/dev"] });
  expect(isError).toBe(false);
  const lines = text.split("\n");
  expect(lines.every((line) => /^docs\/dev\/[^:]+\.md:\d+:# /.test(line))).toBe(true);
  expect(lines.map((line) => line.split(":")[0])).toEqual(
    lines.map((line) => line.split(":")[0]).toSorted(),
  );
});

test("smart case, -i, -F, context, -l and -c", async () => {
  const lower = (await search({ pattern: "ducklake", paths: ["docs/dev"], output: "count" })).text;
  const upper = (await search({ pattern: "DuckLake", paths: ["docs/dev"], output: "count" })).text;
  const sum = (text: string): number =>
    text.split("\n").reduce((n, line) => n + Number(line.split(":").at(-1)), 0);
  expect(sum(lower)).toBeGreaterThan(sum(upper));
  expect(
    (
      await search({
        pattern: "DuckLake",
        case: "insensitive",
        paths: ["docs/dev"],
        output: "count",
      })
    ).text,
  ).toBe(lower);
  expect((await search({ pattern: "(", fixed_strings: true, paths: ["docs/dev"] })).isError).toBe(
    false,
  );
  const files = (await search({ pattern: "QCEW", output: "files_with_matches" })).text.split("\n");
  expect(files.every((line) => /^docs\/\S+\.md$/.test(line))).toBe(true);
  const context = (await search({ pattern: "DuckLake", context: 1, paths: ["docs/dev"] })).text;
  expect(context).toMatch(/^docs\/dev\/\S+\.md-\d+-/m);
  expect(context).toMatch(/^--$/m);
});

test("a long answer is paged, says so first, and its pages add up", async () => {
  const first = await search({ pattern: "the" });
  expect(first.text).toMatch(
    /^Lines 1–[\d,]+ of [\d,]+\. Narrow it [^\n]*\nNext: grep_docs \{"pattern":"the","offset":\d+\}\n\n/,
  );
  const total = Number(/ of ([\d,]+)/.exec(first.text)?.[1]?.replaceAll(",", ""));
  let lines = 0;
  for (let args: unknown = { pattern: "the" }; args !== undefined;) {
    const { text } = await search(args);
    expect(text.length).toBeLessThan(45_000);
    const [note = "", ...rest] = text.split("\n\n");
    const page = rest.join("\n\n").split("\n");
    expect(page.length).toBeLessThanOrEqual(400);
    lines += page.length;
    const next = /\nNext: grep_docs (\{.*\})$/.exec(note)?.[1];
    args = next === undefined ? undefined : JSON.parse(next);
  }
  expect(lines).toBe(total);
});

test("misses, bad patterns and page URLs are answers", async () => {
  expect((await search({ pattern: "zzqqxx", paths: ["docs/dev"] })).text).toMatch(
    /^No matches in the \d+ files searched\.$/,
  );
  const missing = await search({ pattern: "x", paths: ["docs/nope"] });
  expect(missing.isError).toBe(true);
  expect(missing.text).toMatch(/docs\/nope: No such file or directory; under docs\/ are /);
  expect((await search({ pattern: "(unclosed" })).isError).toBe(true);
  expect((await search({ pattern: "^# ", paths: ["https://docs.mallard.fish/"] })).text).toBe(
    (await search({ pattern: "^# ", paths: ["docs/README.md"] })).text,
  );
});

test("the answer is the page as data: its lines, and where it sits in the output", async () => {
  const context = {
    query: () => Promise.reject(new Error("grep_docs runs no SQL")),
    signal: new AbortController().signal,
    call: () => Promise.reject(new Error("grep_docs calls no tool")),
  };
  const outcome = await grep.call(
    { pattern: "DuckLake", context: 1, paths: ["docs/dev"] },
    context,
  );
  if (outcome.isError) throw new Error(outcome.text);
  const page = DEFINITIONS.grep_docs.output.parse(outcome.output);
  expect(page.lines.length).toBe(page.end - page.offset);
  // A line past 1,000 characters is its first 1,000, and says how many more it had.
  expect(page.lines.some((line) => line.kind === "context" && line.cut > 0)).toBe(true);
  expect(outcome.text.split("\n").slice(-page.lines.length)).toEqual(
    page.lines.map((line) =>
      line.kind === "break"
        ? "--"
        : line.kind === "match" || line.kind === "context"
          ? `${line.path}${line.kind === "match" ? ":" : "-"}${String(line.line)}${line.kind === "match" ? ":" : "-"}${line.text}${line.cut === 0 ? "" : ` …(${line.cut.toLocaleString("en-US")} more characters)`}`
          : line.path,
    ),
  );
  const match = page.lines.find((line) => line.kind === "match");
  expect(
    match?.kind === "match" &&
      match.hits.map(([start, end]) => match.text.slice(start, end).toLowerCase()),
  ).toContain("ducklake");
  const counted = await grep.call(
    { pattern: "DuckLake", output: "count", paths: ["docs/dev"] },
    context,
  );
  if (counted.isError) throw new Error(counted.text);
  expect(
    DEFINITIONS.grep_docs.output.parse(counted.output).lines.every((line) => line.kind === "count"),
  ).toBe(true);
});
