// show_tables: the schemas a call's paths pick, each as a tree of its schemas and tables with every
// table's exact row count and comment, from the lake's catalog (lake.ts). The model reads the trees
// as `tree` draws directories; the View draws the same trees, so both tell the same story.

import { DEFINITIONS } from "../definitions";
import { countRows, lakePattern, matches, missed, readCatalog } from "../lake";
import { defineTool } from "../tool";
import View from "./ShowTables.svelte";

/** Claude reads 100,000 characters of an answer; the trees stop short of it, for the notes. */
const ROOM = 90_000;

export interface Table {
  readonly name: string;
  readonly rows: bigint;
  readonly comment: readonly string[];
}

/** A schema and everything under it; the lake itself is the schema with no names. */
export interface Schema {
  readonly name: string;
  /** As SQL names it: lake.data.bls, or lake. */
  readonly path: string;
  /** How many tables it holds, at any depth. */
  readonly count: number;
  readonly schemas: readonly Schema[];
  /** Its own tables, by name; none when the answer is the schemas alone. */
  readonly tables: readonly Table[];
}

export interface Shown {
  /** What the answer says before the trees: paths that picked nothing, and why tables are left out. */
  readonly notes: readonly string[];
  readonly trees: readonly Schema[];
}

const counted = (n: number | bigint, noun: string): string =>
  `${n.toLocaleString("en-US")} ${noun}${n === 1 || n === 1n ? "" : "s"}`;

/** The trees as `tree` draws them: each table with its rows, its comment as SQL comments. */
const draw = (trees: readonly Schema[]): string =>
  trees
    .map((tree) => {
      const lines = [`${tree.path} (${counted(tree.count, "table")})`];
      const walk = (schema: Schema, prefix: string): void => {
        const entries = [...schema.schemas, ...schema.tables];
        for (const [i, entry] of entries.entries()) {
          const last = i === entries.length - 1;
          const branch = `${prefix}${last ? "└── " : "├── "}`;
          const under = `${prefix}${last ? "    " : "│   "}`;
          if ("schemas" in entry) {
            lines.push(`${branch}${entry.name} (${counted(entry.count, "table")})`);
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

export default defineTool({
  name: "show_tables",
  input: DEFINITIONS.show_tables.input,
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
    const grow = (names: readonly string[], withTables: boolean): Schema => {
      const below = tables.filter((table) => within(table.names, names));
      const deeper = below.filter((table) => table.names.length > names.length + 1);
      const children = [...new Set(deeper.map((table) => table.names[names.length] ?? ""))];
      const own = withTables
        ? below.filter((table) => table.names.length === names.length + 1)
        : [];
      return {
        name: catalog.quoted(names.at(-1) ?? "lake"),
        path: ["lake", ...names].map(catalog.quoted).join("."),
        count: below.length,
        schemas: children.map((child) => grow([...names, child], withTables)),
        tables: own.map((table) => ({
          name: catalog.quoted(table.names.at(-1) ?? ""),
          rows: table.rows,
          comment: table.comment,
        })),
      };
    };

    // Whole if it fits; else the schemas alone, with the call for the first of them.
    const whole = picked.map((names) => grow(names, true));
    const drawn = draw(whole);
    if (drawn.length <= ROOM) {
      return { text: [...notes, drawn].join("\n\n"), shown: { notes, trees: whole } };
    }
    const bare = picked.map((names) => grow(names, false));
    const first = bare.flatMap((tree) => tree.schemas)[0];
    if (first === undefined || draw(bare).length > ROOM) {
      throw new Error(
        `${bare.map((tree) => tree.path).join(", ")} hold more than one answer can list: name a narrower schema.`,
      );
    }
    const cut =
      `Its tables would take ${counted(drawn.length, "character")}, more than one answer holds, ` +
      `so here are the schemas alone, each with how many tables it holds.\n` +
      `Next: show_tables ${JSON.stringify({ schemas: [first.path] })}`;
    const shown = { notes: [...notes, cut], trees: bare };
    return { text: [...shown.notes, draw(bare)].join("\n\n"), shown };
  },
  View,
});
