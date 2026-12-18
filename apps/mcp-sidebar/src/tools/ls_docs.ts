// ls_docs: the docs' files as `ls -p` lists them once the shell has expanded each operand, with
// each file's size and title (what an agent picks a doc to read by): the files the operands name,
// by path, then each directory's contents under a `dir:` heading. Only kb/index.json is read.

import { DEFINITIONS } from "../definitions";
import { type DocFile, loadDocs, matcher, nameOf, nearest, operand, parentOf } from "../docs";
import { defineTool } from "../tool";
import View from "./LsDocs.svelte";

export type Entry =
  | { readonly kind: "dir"; readonly name: string }
  | { readonly kind: "file"; readonly name: string; readonly file: DocFile };

/** The files named by path, or one directory's contents under its heading. */
export type Block =
  | { readonly kind: "files"; readonly entries: readonly Entry[] }
  | { readonly kind: "dir"; readonly dir: string; readonly entries: readonly Entry[] };

export interface Listing {
  /** What ls says of each operand that names nothing, and what is there instead. */
  readonly missing: readonly string[];
  readonly blocks: readonly Block[];
}

/** Code-point order, as `LC_ALL=C ls` sorts. */
const byName = (a: Entry, b: Entry): number => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);

/** A block as the model reads it: size right-aligned, name padded, title; a directory ends in /. */
export const lines = (block: Block): string[] => {
  const width = Math.max(
    ...block.entries.map((e) => (e.kind === "file" ? String(e.file.bytes) : "").length),
  );
  const names = Math.max(...block.entries.map((e) => e.name.length + 1));
  return [
    ...(block.kind === "dir" ? [`${block.dir}:`] : []),
    ...block.entries.map((e) =>
      e.kind === "dir"
        ? `${" ".repeat(width)}  ${e.name}/`
        : `${String(e.file.bytes).padStart(width)}  ${e.name.padEnd(names)} ${e.file.title}`,
    ),
  ];
};

export default defineTool({
  name: "ls_docs",
  input: DEFINITIONS.ls_docs.input,
  run: async ({ paths }) => {
    const docs = await loadDocs();
    const missing: string[] = [];
    const files = new Map<string, DocFile>();
    const dirs = new Set<string>();
    for (const written of paths) {
      const matches = matcher(operand(docs, written));
      const named = docs.files.filter(({ path }) => matches(path, "file"));
      const namedDirs = docs.dirs.filter((dir) => matches(dir, "dir"));
      if (named.length + namedDirs.length === 0) {
        missing.push(
          `ls: cannot access '${written}': no such file or directory; ${nearest(docs, written)}`,
        );
      }
      for (const file of named) files.set(file.path, file);
      for (const dir of namedDirs) dirs.add(dir);
    }
    const blocks: Block[] = [
      ...(files.size > 0
        ? [
            {
              kind: "files",
              entries: [...files.values()]
                .map((file) => ({ kind: "file", name: file.path, file }) as const)
                .sort(byName),
            } as const,
          ]
        : []),
      ...[...dirs].sort().map(
        (dir) =>
          ({
            kind: "dir",
            dir,
            entries: [
              ...docs.dirs
                .filter((sub) => parentOf(sub) === dir)
                .map((sub) => ({ kind: "dir", name: nameOf(sub) }) as const),
              ...docs.files
                .filter(({ path }) => parentOf(path) === dir)
                .map((file) => ({ kind: "file", name: nameOf(file.path), file }) as const),
            ].sort(byName),
          }) as const,
      ),
    ];
    // Nothing named at all fails the call, with what is there instead.
    if (blocks.length === 0) throw new Error(missing.join("\n"));
    // Bounded by the docs themselves: every file and directory at most once (about 7,000
    // characters for all of them, 2026-12-18), so no paging.
    const text = [missing.join("\n"), ...blocks.map((block) => lines(block).join("\n"))]
      .filter((part) => part !== "")
      .join("\n\n");
    return { text, shown: { missing, blocks } };
  },
  View,
});
