// show_tables: the schemas a call's paths pick, each as a tree of its schemas and tables with every
// table's exact row count and comment, from the lake's catalog (lake.ts). The answer is the trees
// as data (DEFINITIONS.show_tables.output); the model reads them as `tree` draws directories, and
// the View draws the same trees, so both tell the same story.

import type { z } from "zod";
import { DEFINITIONS, type LakeSchema } from "../definitions";
import { countRows, lakePattern, matches, missed, readCatalog } from "../lake";
import { defineTool } from "../tool";
import View from "./ShowTables.svelte";

/** Claude reads 100,000 characters of an answer; the trees stop short of it, for the notes. */
const ROOM = 90_000;

export type Shown = z.output<typeof DEFINITIONS.show_tables.output>;

const counted = (n: number, noun: string): string =>
  `${n.toLocaleString("en-US")} ${noun}${n === 1 ? "" : "s"}`;

/** The trees as `tree` draws them: each table with its rows, its comment as SQL comments. */
const draw = (trees: readonly LakeSchema[]): string =>
  trees
    .map((tree) => {
      const lines = [`${tree.path} (${counted(tree.table_count, "table")})`];
      const walk = (schema: LakeSchema, prefix: string): void => {
        const entries = [...schema.schemas, ...schema.tables];
        for (const [i, entry] of entries.entries()) {
          const last = i === entries.length - 1;
          const branch = `${prefix}${last ? "└── " : "├── "}`;
          const under = `${prefix}${last ? "    " : "│   "}`;
          if ("schemas" in entry) {
            lines.push(`${branch}${entry.name} (${counted(entry.table_count, "table")})`);
            walk(entry, under);
          } else {
            const [first, ...rest] = entry.comment;
            const about = first === undefined ? "" : ` -- ${first}`;
            lines.push(`${branch}${entry.name} (${counted(entry.rows, "row")})${about}`);
            lines.push(...rest.map((line) => `${under}-- ${line}`));
          }
        }
      };
      walk(tree, "");
      return lines.join("\n");
    })
    .join("\n\n");

/** The answer as the model reads it: the notes, then the trees. */
const text = ({ notes, trees }: Shown): string => [...notes, draw(trees)].join("\n\n");

export default defineTool({
  name: "show_tables",
  input: DEFINITIONS.show_tables.input,
  output: DEFINITIONS.show_tables.output,
  run: async ({ schemas }, context) => {
    const catalog = await readCatalog(context);
    // A schema is a leading run of some table's names (the lake, the empty run, included).
    const key = (names: readonly string[]): string => names.join("\0");
    const all = [
      ...new Map(
        catalog.tables.flatMap(({ names }) =>
          Array.from({ length: names.length }, (_, i) => {
            const run = names.slice(0, i);
            return [key(run), run] as const;
          }),
        ),
      ).values(),
    ];
    const within = (inner: readonly string[], outer: readonly string[]): boolean =>
      outer.length <= inner.length && outer.every((name, i) => inner[i] === name);
    const notes: string[] = [];
    const found = new Map(
      [...new Set(schemas)].flatMap((path) => {
        const { pattern } = lakePattern(path);
        const hits = all.filter((names) => matches(pattern, names, false));
        if (hits.length === 0) notes.push(missed(catalog, path, "schema"));
        return hits.map((names) => [key(names), names] as const);
      }),
    );
    // One picked twice, or under another picked, is drawn once, inside the other.
    const picked = [...found.values()].filter(
      (names) =>
        ![...found.values()].some((outer) => outer.length < names.length && within(names, outer)),
    );
    if (picked.length === 0) throw new Error(notes.join("\n"));

    // The catalog lists tables by their names, so children and tables come out in order.
    const tables = await countRows(
      catalog.tables.filter(({ names }) => picked.some((top) => within(names, top))),
      context,
    );
    const grow = (names: readonly string[], withTables: boolean): LakeSchema => {
      const below = tables.filter((table) => within(table.names, names));
      const deeper = below.filter((table) => table.names.length > names.length + 1);
      const children = [...new Set(deeper.map((table) => table.names[names.length] ?? ""))];
      const own = withTables
        ? below.filter((table) => table.names.length === names.length + 1)
        : [];
      return {
        name: catalog.quoted(names.at(-1) ?? "lake"),
        path: ["lake", ...names].map(catalog.quoted).join("."),
        table_count: below.length,
        schemas: children.map((child) => grow([...names, child], withTables)),
        tables: own.map((table) => ({
          name: catalog.quoted(table.names.at(-1) ?? ""),
          path: table.path,
          rows: Number(table.rows),
          comment: [...table.comment],
        })),
      };
    };

    // Whole if it fits; else the schemas alone, with the call for the first of them.
    // The trees as JSON hold keys and each table's path besides, so they have twice the room.
    const whole = picked.map((names) => grow(names, true));
    const size = Math.max(draw(whole).length, JSON.stringify(whole).length / 2);
    if (size <= ROOM) {
      const output = { notes, complete: true, trees: whole };
      return { output, shown: output };
    }
    const bare = picked.map((names) => grow(names, false));
    const first = bare.flatMap((tree) => tree.schemas)[0];
    if (first === undefined || draw(bare).length > ROOM) {
      throw new Error(
        `${bare.map((tree) => tree.path).join(", ")} hold more than one answer can list: name a narrower schema.`,
      );
    }
    const cut =
      `Its tables would take ${counted(Math.round(size), "character")}, more than one answer holds, ` +
      `so here are the schemas alone, each with how many tables it holds.\n` +
      `Next: show_tables ${JSON.stringify({ schemas: [first.path] })}`;
    const output = { notes: [...notes, cut], complete: false, trees: bare };
    return { output, shown: output };
  },
  text,
  View,
});
