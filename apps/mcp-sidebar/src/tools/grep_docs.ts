// grep_docs: the docs' markdown searched with a JavaScript regex, printed as `rg -n` prints it,
// in pages the sidebar can draw whole. It runs on the page, not in the engine worker: each file is
// fetched once per sidebar (2.9 MB for all 89) and a search over all of them is a few ms of
// regex, which would otherwise wait behind DuckDB's queries. The answer is the page as data
// (DEFINITIONS.grep_docs.output); the model's text and the View are its lines printed.

import type { z } from "zod";
import { DEFINITIONS } from "../definitions";
import { type DocFile, loadDocs, markdownUrl, nearest, select } from "../docs";
import { defineTool } from "../tool";
import View from "./GrepDocs.svelte";

export type Args = z.output<typeof DEFINITIONS.grep_docs.input>;
export type Shown = z.output<typeof DEFINITIONS.grep_docs.output>;
type Line = Shown["lines"][number];

/** A page: few enough lines for the sidebar to draw whole and the model to read in one go. */
const PAGE_LINES = 400;
const PAGE_CHARS = 40_000;
/** A page's lines as JSON, which hold each line's path and hits besides its text. */
const PAGE_JSON = 2 * PAGE_CHARS;
/** A longer line is cut, and says by how much. */
const LINE_CHARS = 1_000;

const texts = new Map<string, Promise<string>>();
/** A file's markdown, fetched once per sidebar (kb/ changes only with a deploy). */
const read = (file: DocFile, signal: AbortSignal): Promise<string> => {
  const cached = texts.get(file.path);
  if (cached !== undefined) return cached;
  const reading = (async () => {
    const response = await fetch(markdownUrl(file.path), { signal });
    if (!response.ok) throw new Error(`${file.path}: answered ${String(response.status)}`);
    return response.text();
  })();
  texts.set(file.path, reading);
  reading.catch(() => texts.delete(file.path));
  return reading;
};

const quote = (arg: string): string =>
  /^[\w./:@%+=,-]+$/.test(arg) ? arg : `'${arg.replaceAll("'", `'\\''`)}'`;
const count = (n: number): string => n.toLocaleString("en-US");

/** A line as rg prints it: `prefix` (path:N: or path-N-, or -- between groups), then `text`, with `hits` marked in it. */
export const printed = (
  line: Line,
): { prefix: string; text: string; hits: readonly (readonly [number, number])[] } => {
  switch (line.kind) {
    case "match":
    case "context": {
      const sep = line.kind === "match" ? ":" : "-";
      const more = line.cut === 0 ? "" : ` …(${count(line.cut)} more characters)`;
      return {
        prefix: `${line.path}${sep}${String(line.line)}${sep}`,
        text: `${line.text}${more}`,
        hits: line.kind === "match" ? line.hits : [],
      };
    }
    case "break":
      return { prefix: "--", text: "", hits: [] };
    case "file":
      return { prefix: "", text: line.path, hits: [] };
    case "count":
      return { prefix: "", text: `${line.path}:${String(line.count)}`, hits: [] };
  }
};

/** The answer as the model reads it: the note, then the page's lines. */
const text = ({ note, lines }: Shown): string =>
  [
    note,
    lines
      .map(printed)
      .map((line) => line.prefix + line.text)
      .join("\n"),
  ]
    .filter((part) => part !== "")
    .join("\n\n");

/** The call as the rg command it stands for, which the View prints as its prompt line. */
export const command = (
  { pattern, paths, case: casing, fixed_strings, context, output }: Args,
  { offset, end, total }: Shown,
): string =>
  [
    "rg -n",
    { smart: "-S", sensitive: "-s", insensitive: "-i" }[casing],
    fixed_strings ? "-F" : "",
    context > 0 ? `-C ${String(context)}` : "",
    { lines: "", files_with_matches: "-l", count: "-c" }[output],
    pattern.startsWith("-") ? "-e" : "",
    quote(pattern),
    ...paths.map(quote),
    end > offset && (offset > 0 || end < total)
      ? `| sed -n '${String(offset + 1)},${String(end)}p'`
      : "",
  ]
    .filter((part) => part !== "")
    .join(" ");

export default defineTool({
  name: "grep_docs",
  input: DEFINITIONS.grep_docs.input,
  output: DEFINITIONS.grep_docs.output,
  run: async (args, { signal }) => {
    const { pattern, paths, case: casing, fixed_strings, context, output, offset } = args;
    const docs = await loadDocs();

    // Each file once, in the order its first path names it, as rg searches its operands.
    const missing = paths.filter((written) => select(docs, written).length === 0);
    const files = [...new Set(paths.flatMap((written) => select(docs, written)))];
    const complaints = missing.map(
      (written) => `rg: ${written}: No such file or directory; ${nearest(docs, written)}`,
    );
    if (files.length === 0) throw new Error(complaints.join("\n"));

    // rg's -S: insensitive unless the pattern has an uppercase letter outside an escape (\S, \p{Lu}).
    const source = fixed_strings ? pattern.replace(/[.*+?^${}()|[\]\\/-]/g, "\\$&") : pattern;
    const literal = fixed_strings
      ? pattern
      : pattern.replace(/\\(?:[pPk]\{[^}]*\}|x[\da-fA-F]{2}|u[\da-fA-F]{4}|c[A-Za-z]|.)/gu, "");
    const insensitive =
      casing === "insensitive" || (casing === "smart" && !/\p{Lu}/u.test(literal));
    // Unicode mode where the pattern parses in it (\p{…}, astral classes), else the looser
    // syntax, which forgives escapes like \- or \: that rg's regex takes.
    const flags = `g${insensitive ? "i" : ""}`;
    let regex: RegExp;
    try {
      regex = new RegExp(source, `${flags}u`);
    } catch {
      regex = new RegExp(source, flags);
    }

    const all: Line[] = [];
    const bodies = await Promise.all(files.map((file) => read(file, signal)));
    files.forEach((file, f) => {
      const body = bodies[f] ?? "";
      const rows = (body.endsWith("\n") ? body.slice(0, -1) : body).split("\n");
      const hitsOf = (row: string): [number, number][] =>
        [...row.matchAll(regex)].map((m) => [m.index, m.index + m[0].length]);
      const matched = rows.flatMap((row, i) => (hitsOf(row).length > 0 ? [i] : []));
      if (matched.length === 0) return;
      const { path } = file;
      if (output === "files_with_matches") return void all.push({ kind: "file", path });
      if (output === "count") return void all.push({ kind: "count", path, count: matched.length });
      // Match lines path:N:, context lines path-N-, and -- between groups that do not touch.
      const isMatch = new Set(matched);
      let last = -1;
      if (context > 0 && all.length > 0) all.push({ kind: "break" });
      for (const at of matched) {
        const from = Math.max(at - context, last + 1);
        const to = Math.min(at + context, rows.length - 1);
        if (context > 0 && last >= 0 && from > last + 1) all.push({ kind: "break" });
        for (let i = from; i <= to; i++) {
          const row = (rows[i] ?? "").replace(/\r$/, "");
          const kept = { path, line: i + 1, text: row.slice(0, LINE_CHARS) };
          const cut = Math.max(row.length - LINE_CHARS, 0);
          all.push(
            isMatch.has(i)
              ? {
                  kind: "match",
                  ...kept,
                  cut,
                  hits: hitsOf(row)
                    .filter(([start]) => start < LINE_CHARS)
                    .slice(0, 100)
                    .map(([start, stop]) => [start, Math.min(stop, LINE_CHARS)]),
                }
              : { kind: "context", ...kept, cut },
          );
        }
        last = Math.max(last, to);
      }
    });

    // Whole lines from `offset`, up to a page.
    let end = offset;
    let chars = 0;
    let json = 0;
    for (const line of all.slice(offset, offset + PAGE_LINES)) {
      const { prefix, text: written } = printed(line);
      chars += prefix.length + written.length + 1;
      json += JSON.stringify(line).length + 1;
      if (end > offset && (chars > PAGE_CHARS || json > PAGE_JSON)) break;
      end += 1;
    }
    const next = JSON.stringify({
      pattern,
      ...(JSON.stringify(paths) === '["docs"]' ? {} : { paths }),
      ...(casing === "smart" ? {} : { case: casing }),
      ...(fixed_strings ? { fixed_strings } : {}),
      ...(context === 0 ? {} : { context }),
      ...(output === "lines" ? {} : { output }),
      offset: end,
    });
    const place =
      all.length === 0
        ? `No matches in the ${count(files.length)} file${files.length === 1 ? "" : "s"} searched.`
        : offset >= all.length
          ? `offset ${count(offset)} is past the end: the output has ${count(all.length)} lines.`
          : end < all.length
            ? `Lines ${count(offset + 1)}–${count(end)} of ${count(all.length)}. Narrow it (fewer paths, output "count"), or read on:\nNext: grep_docs ${next}`
            : offset > 0
              ? `Lines ${count(offset + 1)}–${count(end)} of ${count(all.length)}, the last.`
              : "";
    const note = [...complaints, place].filter((part) => part !== "").join("\n");
    const answer = { note, offset, end, total: all.length, lines: all.slice(offset, end) };
    return { output: answer, shown: answer };
  },
  text,
  View,
});
