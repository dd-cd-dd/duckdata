// ls_docs: the docs' files as `ls -p` lists them once the shell has expanded each operand, with
// each file's size and title (what an agent picks a doc to read by): the files the operands name,
// by path, then each directory's contents under a `dir:` heading. The answer is the listing as
// data (DEFINITIONS.ls_docs.output), printed as ls prints it. Only kb/index.json is read.

import type { z } from "zod";
import { DEFINITIONS } from "../definitions";
import { type DocFile, loadDocs, matcher, nameOf, nearest, operand, parentOf } from "../docs";
import { defineTool } from "../tool";
import View from "./LsDocs.svelte";

export type Listing = z.output<typeof DEFINITIONS.ls_docs.output>;
/** The files named by path, or one directory's contents under its heading. */
export type Block = Listing["blocks"][number];
export type Entry = Block["entries"][number];

/** Code-point order, as `LC_ALL=C ls` sorts. */
const byName = (a: Entry, b: Entry): number => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);

/** A block as the model reads it: size right-aligned, name padded, title; a directory ends in /. */
export const lines = (block: Block): string[] => {
  const width = Math.max(
    ...block.entries.map((e) => (e.kind === "file" ? String(e.bytes) : "").length),
  );
  const names = Math.max(...block.entries.map((e) => e.name.length + 1));
  return [
    ...(block.kind === "dir" ? [`${block.dir}:`] : []),
    ...block.entries.map((e) =>
      e.kind === "dir"
        ? `${" ".repeat(width)}  ${e.name}/`
        : `${String(e.bytes).padStart(width)}  ${e.name.padEnd(names)} ${e.title}`,
    ),
  ];
};

/** The answer as the model reads it: what named nothing, then each block. */
const text = ({ missing, blocks }: Listing): string =>
  [missing.join("\n"), ...blocks.map((block) => lines(block).join("\n"))]
    .filter((part) => part !== "")
    .join("\n\n");

export default defineTool({
  name: "ls_docs",
  input: DEFINITIONS.ls_docs.input,
  output: DEFINITIONS.ls_docs.output,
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
                .map((file) => ({ kind: "file", name: file.path, ...file }) as const)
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
                .map((file) => ({ kind: "file", name: nameOf(file.path), ...file }) as const),
            ].sort(byName),
          }) as const,
      ),
    ];
    // Nothing named at all fails the call, with what is there instead.
    if (blocks.length === 0) throw new Error(missing.join("\n"));
    // Bounded by the docs themselves: every file and directory at most once (about 7,000
    // characters for all of them, 2026-12-18), so no paging.
    const output = { missing, blocks };
    return { output, shown: output };
  },
  text,
  View,
});
