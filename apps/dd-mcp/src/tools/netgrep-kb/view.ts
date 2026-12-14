// grep_docs in the view: the files the paths select (src/kb/), each searched by netgrep with
// ripgrep's regex engine as it streams from the site, printed as `rg -n -H --sort path` prints. It
// runs on the page: a search is a fetch with a short synchronous regex pass over each block between
// awaits (every one of the 88 docs fetched and searched in 54 to 90 ms in Node, 2026-12-13), so a
// worker would take nothing off the page worth its start-up, and the DuckDB worker would make it
// wait behind queries. netgrep is imported on the first search, not with the page: importing it
// starts its 1.17 MB wasm download, which no other tool's view needs.

import type { NetgrepHit } from "@netgrep/netgrep";
import { KB_LINE_BYTES, type KbFile, kbFileUrl, kbNearest, kbSelect, loadKb } from "../../kb/kb";
import { implementTool } from "../../view/tool";
import { ANSWER_CHARS, count, counted, next, ONE_ANSWER } from "../../answer";
import definition from "./tool";
import View from "./View.svelte";

/** One line of rg's output, with what the view needs to draw it: its file and its matches. */
export type Line =
  | {
      readonly kind: "match" | "context";
      readonly file: KbFile;
      readonly line: number;
      readonly text: string;
      /** UTF-16 offsets of each match in `text`; none on a context line. */
      readonly ranges: readonly { readonly start: number; readonly end: number }[];
    }
  | { readonly kind: "separator" }
  | { readonly kind: "path"; readonly file: KbFile }
  | { readonly kind: "count"; readonly file: KbFile; readonly count: number };

export interface Shown {
  /** The page of output the agent was given. */
  readonly lines: readonly Line[];
  /** Where the page starts in the whole output, and the whole output's length, in lines. */
  readonly offset: number;
  readonly total: number;
  /** How many files were searched, and the paths that selected none. */
  readonly searched: number;
  readonly missing: readonly string[];
}

/** Each output line as rg prints it: `:` after a match line's path and number, `-` after a context line's. */
const printed = (line: Line): string =>
  line.kind === "separator"
    ? "--"
    : line.kind === "path"
      ? line.file.path
      : line.kind === "count"
        ? `${line.file.path}:${String(line.count)}`
        : `${line.file.path}${line.kind === "match" ? ":" : "-"}${String(line.line)}${line.kind === "match" ? ":" : "-"}${line.text}`;

/**
 * What is left for output lines in one answer once its note is written: the note is a line of
 * fixed words, three numbers and the next call, whose arguments are the agent's own (a pattern
 * and paths), so it is counted as it is written. It protects the 100,000 characters Claude keeps
 * of an answer (ANSWER_CHARS), which would otherwise drop the rest without a word; every line
 * past a page is reached with `offset`.
 */
const NOTE_CHARS = 300;

/**
 * The files this page has read whole and found the size its index lists. kb/ is served no-cache,
 * so every fetch would otherwise revalidate: 88 requests per search of docs/, which took 250 ms of
 * a 273 ms repeat search in Chromium against wrangler (2026-12-13). The index is kept for the
 * page's life (loadKb), so a file checked against it once is read from the browser's cache after
 * that (force-cache), and a repeat search fetches nothing. An entry the cache has dropped is
 * fetched again and checked again.
 */
const checked = new Set<string>();

export default implementTool(definition, {
  run: async (input, { site, signal, progress }) => {
    const [kb, { grep }] = await Promise.all([loadKb(site), import("@netgrep/netgrep")]);
    const selections = input.paths.map((path) => ({ path, files: kbSelect(kb, path) }));
    const missing = selections.filter(({ files }) => files.length === 0).map(({ path }) => path);
    // As rg searches its operands, in the order given and each one's files in path order (--sort
    // path); but a file is searched once, where rg would search it again for each operand that
    // names it, so overlapping paths (docs/**/*qcew*, docs/dev docs/dev/x.md) spend no page on
    // repeats. A single glob is read the same way, as ls_docs reads its operands.
    const files = [...new Set(selections.flatMap(({ files }) => files))];
    // rg's own complaint for a path that names nothing, then what is there instead. Nothing
    // selected at all fails the call.
    const complaints = [
      ...missing.map((path) => `rg: ${path}: No such file or directory (os error 2)`),
      ...missing.map((path) => `${path} names nothing: ${kbNearest(kb, path)}.`),
    ].join("\n");
    if (files.length === 0) throw new Error(complaints);

    // rg's flags, as the pattern netgrep is given: -F escapes what Rust's regex treats as syntax
    // (regex::escape's set), -w is rg 14's own `\b{start-half}…\b{end-half}`, and -s / -i are an
    // inline flag, which overrides netgrep's smart case (rg's -S) for the whole pattern.
    const body = input.fixed_strings
      ? input.pattern.replace(/[\\.+*?()|[\]{}^$#&\-~]/g, "\\$&")
      : input.pattern;
    const pattern = `${{ smart: "", sensitive: "(?-i)", insensitive: "(?i)" }[input.case]}${
      input.word_regexp ? String.raw`\b{start-half}(?:${body})\b{end-half}` : body
    }`;
    // As rg 14: -B and -A override -C for their side, whichever comes first.
    const before = input.before_context ?? input.context;
    const after = input.after_context ?? input.context;
    // Context goes with printed lines only: rg ignores it for -l, --files-without-match and -c.
    const contextual =
      (before > 0 || after > 0) && (input.output === "lines" || input.output === "only_matching");

    // Every file at once: the fetches overlap, and each is a static file of the site that spends
    // no function quota. A pattern netgrep refuses fails each search before its fetch, with
    // ripgrep's own message. Each file is read whole (the largest is 258 kB), so its size can be
    // checked against the index: netgrep searches whatever body comes back, and a file this
    // view's index names but the site no longer serves (the docs published again while the view
    // stayed open) would otherwise be searched as the site's 404 page.
    let finished = 0;
    const perFile = await Promise.all(
      files.map(async (file): Promise<Line[]> => {
        const url = kbFileUrl(site, file.path).href;
        const hits: NetgrepHit[] = [];
        let read = 0;
        try {
          for await (const hit of grep(url, pattern, {
            fetch: { signal, cache: checked.has(url) ? "force-cache" : "default" },
            maxLineBytes: KB_LINE_BYTES,
            onProgress: (bytes) => (read = bytes),
          })) {
            hits.push(hit);
          }
        } catch (error) {
          // fetch fails with a TypeError that names no URL ("Failed to fetch"). netgrep awaits
          // its engine's wasm inside the same loop, and a failed load of that is the same
          // TypeError, kept for the module's life, so the answer names both. A refused pattern
          // has rg 14's own message; where rg would go on to suggest a flag (--pcre2, -U) the
          // answer says this tool has neither, and what to do instead.
          if (error instanceof TypeError) {
            throw new Error(
              `${file.path} could not be fetched from ${url}, or the search engine (a .wasm under ${site.href}assets/) could not load (${error.message}). Calling the server's grep_docs opens a new view, which loads both again.`,
              { cause: error },
            );
          }
          const message = error instanceof Error ? error.message : String(error);
          const hint = /look-around|backreferences/.test(message)
            ? "grep_docs has no look-around or backreferences (rg's --pcre2): match more and narrow it, with only_matching or a second search."
            : message.includes(String.raw`literal "\n" is not allowed`)
              ? "grep_docs has no multiline mode (-U): a match is within one line. Search for one line's part and read around it with context."
              : "";
          throw new Error(hint ? `${message}\n\n${hint}` : message, { cause: error });
        }
        if (read !== file.bytes) {
          throw new Error(
            `${file.path}: ${url} sent ${String(read)} bytes where the index lists ${String(file.bytes)}. The docs were published again after this view loaded; a new view searches them.`,
          );
        }
        checked.add(url);
        finished += 1;
        progress((100 * finished) / files.length);

        // -m: the first max_count matching lines. A later match that falls in their context is
        // still printed as a match, and does not extend it, as rg 13 and 14 both do.
        const kept = hits.slice(0, input.max_count);
        if (input.output === "files_with_matches")
          return hits.length > 0 ? [{ kind: "path", file }] : [];
        if (input.output === "files_without_match")
          return hits.length === 0 ? [{ kind: "path", file }] : [];
        if (input.output === "count") {
          return kept.length > 0 ? [{ kind: "count", file, count: kept.length }] : [];
        }
        // -o prints every match, empty ones too (`^` gives `path:N:`), as rg does.
        const matched = (hit: NetgrepHit): Line[] =>
          input.output === "only_matching"
            ? hit.ranges.map(({ start, end }) => ({
                kind: "match",
                file,
                line: hit.lineNumber,
                text: hit.line.slice(start, end),
                ranges: [{ start: 0, end: end - start }],
              }))
            : [{ kind: "match", file, line: hit.lineNumber, text: hit.line, ranges: hit.ranges }];
        if (!contextual || kept.length === 0) return kept.flatMap(matched);
        // Context lines are the file's own, so a file with a match is read once more, whole. It
        // is split on \n alone, as netgrep splits it, with a \r kept as rg keeps it.
        const response = await fetch(url, { signal, cache: "force-cache" });
        if (!response.ok)
          throw new Error(`${file.path}: ${url} answered ${String(response.status)}`);
        const text = await response.text();
        const all = text.endsWith("\n") ? text.slice(0, -1).split("\n") : text.split("\n");
        const byLine = new Map(hits.map((hit) => [hit.lineNumber, hit]));
        const out: Line[] = [];
        let last = 0;
        for (const hit of kept) {
          const from = Math.max(1, hit.lineNumber - before, last + 1);
          const to = Math.min(all.length, hit.lineNumber + after);
          if (from > to) continue;
          if (last > 0 && from > last + 1) out.push({ kind: "separator" });
          all.slice(from - 1, to).forEach((text, i) => {
            const at = byLine.get(from + i);
            out.push(
              ...(at
                ? matched(at)
                : [{ kind: "context", file, line: from + i, text, ranges: [] } as const]),
            );
          });
          last = to;
        }
        return out;
      }),
    );
    // With context on, rg puts `--` between groups of different files too.
    const all = perFile
      .filter((lines) => lines.length > 0)
      .flatMap((lines, i) =>
        contextual && i > 0 ? [{ kind: "separator" } as const, ...lines] : lines,
      );

    const shown = { offset: input.offset, total: all.length, searched: files.length, missing };
    const note = (...lines: string[]): string =>
      [complaints, ...lines].filter((line) => line !== "").join("\n");
    if (input.offset >= all.length) {
      return {
        text: note(
          all.length === 0
            ? `${input.output === "files_without_match" ? "Every file has a match" : "Nothing matches"} in the ${counted(files.length, "file")} searched.`
            : `offset ${count(input.offset)} is past the end: the output has ${counted(all.length, "line")}.`,
        ),
        shown: { ...shown, lines: [] },
      };
    }
    // The next page's call, with only the arguments the agent gave or that differ from the default.
    const defaults: Readonly<Record<string, unknown>> = definition.input.parse({
      pattern: input.pattern,
    });
    const given = Object.fromEntries(
      Object.entries(input).filter(
        ([key, value]) => JSON.stringify(value) !== JSON.stringify(defaults[key]),
      ),
    );
    const paging = (end: number): string =>
      `Lines ${count(input.offset + 1)}–${count(end)} of ${count(all.length)} fit in ${ONE_ANSWER}. Narrow it (fewer paths, max_count, or output "count"), or read on:\n${next(
        "grep_docs",
        { pattern: input.pattern, ...given, offset: end },
      )}`;
    // Whole lines up to the page; the build keeps every line under 64 KiB, so one always fits.
    const room = ANSWER_CHARS - complaints.length - NOTE_CHARS - paging(all.length).length;
    let chars = 0;
    let end = input.offset;
    for (const line of all.slice(input.offset)) {
      const length = printed(line).length + 1;
      if (end > input.offset && chars + length > room) break;
      chars += length;
      end += 1;
    }
    const page = all.slice(input.offset, end);
    const said = note(
      end < all.length
        ? paging(end)
        : input.offset > 0
          ? `Lines ${count(input.offset + 1)}–${count(end)} of ${count(all.length)}, the last.`
          : "",
    );
    return {
      text: [said, page.map(printed).join("\n")].filter((part) => part !== "").join("\n\n"),
      shown: { ...shown, lines: page },
    };
  },
  View,
});
