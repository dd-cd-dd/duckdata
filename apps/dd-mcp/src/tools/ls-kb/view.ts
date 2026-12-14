// ls_docs in the view: the knowledge base's index (src/kb/) listed as GNU `ls -p` lists a tree,
// after the shell has expanded each glob: the files the operands name by their paths, then each
// directory's contents under a `dir:` heading when there is more than one operand, sorted by
// name in the C locale (as the index is). Everything comes from kb/index.json: nothing is fetched
// per file.

import { globMatcher, type KbFile, kbNearest, kbOperand, loadKb } from "../../kb/kb";
import { implementTool } from "../../view/tool";
import { ANSWER_CHARS, counted, ONE_ANSWER } from "../../answer";
import definition from "./tool";
import View from "./View.svelte";

export type Entry =
  | { readonly kind: "dir"; readonly name: string }
  | { readonly kind: "file"; readonly name: string; readonly file: KbFile };

/** A block of the listing: the files named as operands, or one directory's contents. */
export type Section =
  | { readonly kind: "operands"; readonly entries: readonly Entry[] }
  | {
      readonly kind: "dir";
      /** The directory as ls heads it: `docs/dev`, or `docs/dev/` when its operand ended in /. */
      readonly dir: string;
      readonly entries: readonly Entry[];
    };

export interface Shown {
  /** The operands that name nothing, as ls complains of them. */
  readonly missing: readonly string[];
  readonly sections: readonly Section[];
  /** Whether each directory has a heading: ls gives them when it has more than one operand. */
  readonly headed: boolean;
}

const parent = (path: string): string => path.slice(0, path.lastIndexOf("/"));
/** Code-point order, as `LC_ALL=C ls` sorts (and as the index is sorted). */
const before = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

export default implementTool(definition, {
  run: async ({ paths, long }, { site }) => {
    const kb = await loadKb(site);
    const missing: string[] = [];
    const files = new Set<KbFile>();
    // Each directory named, by the name ls heads it with, which is the shell's expansion: that
    // keeps a glob's trailing / (`docs/*/` heads `docs/dev/:`), and the / before a trailing ** that
    // matched no directory (`docs/**` heads `docs/:`). Named twice, it is listed once.
    const dirs = new Map<string, string>();
    for (const path of paths) {
      const matches = globMatcher(kbOperand(kb, path));
      const named = kb.files.filter((file) => matches(file.path, "file"));
      const namedDirs = kb.dirs.filter((dir) => matches(dir, "dir"));
      if (named.length + namedDirs.length === 0) missing.push(path);
      for (const file of named) files.add(file);
      for (const dir of namedDirs.filter((dir) => !dirs.has(dir))) {
        const slashed =
          path.endsWith("/") ||
          (path.endsWith("/**") && globMatcher(path.slice(0, -3))(dir, "dir"));
        dirs.set(dir, slashed ? `${dir}/` : dir);
      }
    }
    const sections: Section[] = [
      ...(files.size > 0
        ? [
            {
              kind: "operands",
              entries: [...files]
                .map((file) => ({ kind: "file", name: file.path, file }) as const)
                .sort((a, b) => before(a.name, b.name)),
            } as const,
          ]
        : []),
      ...[...dirs]
        .sort(([, a], [, b]) => before(a, b))
        .map(
          ([dir, name]) =>
            ({
              kind: "dir",
              dir: name,
              entries: [
                ...kb.dirs
                  .filter((sub) => parent(sub) === dir)
                  .map((sub) => ({ kind: "dir", name: sub.slice(dir.length + 1) }) as const),
                ...kb.files
                  .filter((file) => parent(file.path) === dir)
                  .map(
                    (file) =>
                      ({ kind: "file", name: file.path.slice(dir.length + 1), file }) as const,
                  ),
              ].sort((a, b) => before(a.name, b.name)),
            }) as const,
        ),
    ];
    const headed = files.size + dirs.size + missing.length > 1;

    // -l: the size right-aligned, the name padded, then the title and the page, as columns.
    const listed = (entries: readonly Entry[]): string[] => {
      if (!long)
        return entries.map((entry) => (entry.kind === "dir" ? `${entry.name}/` : entry.name));
      const sizes = Math.max(
        ...entries.map((e) => (e.kind === "file" ? String(e.file.bytes).length : 0)),
      );
      const names = Math.max(...entries.map((e) => e.name.length + (e.kind === "dir" ? 1 : 0)));
      return entries.map((entry) =>
        entry.kind === "dir"
          ? `${" ".repeat(sizes)}  ${entry.name}/`
          : `${String(entry.file.bytes).padStart(sizes)}  ${entry.name.padEnd(names)}  ${entry.file.title}  ${entry.file.url}`,
      );
    };
    const blocks = sections.map((section) =>
      [
        ...(section.kind === "dir" && headed ? [`${section.dir}:`] : []),
        ...listed(section.entries),
      ].join("\n"),
    );
    // ls's own complaint for an operand that names nothing, then what is there instead. Nothing
    // named at all fails the call.
    const complaints = [
      ...missing.map((path) => `ls: cannot access '${path}': No such file or directory`),
      ...missing.map((path) => `${path} names nothing: ${kbNearest(kb, path)}.`),
    ].join("\n");
    if (sections.length === 0) throw new Error(complaints);
    const text = [complaints, blocks.join("\n\n")].filter((part) => part !== "").join("\n");
    // A listing of every doc is 17,413 characters in long form (docs/**/*.md, 2026-12-13), so
    // only many operands make one longer. Claude would drop its end without a word (ANSWER_CHARS),
    // so it is refused with its size rather than cut; the view still draws all of it.
    if (text.length > ANSWER_CHARS) {
      throw new Error(
        `The listing is ${counted(text.length, "character")}, longer than ${ONE_ANSWER}: list fewer paths, or one directory at a time.`,
      );
    }
    return { text, shown: { missing, sections, headed } };
  },
  View,
});
