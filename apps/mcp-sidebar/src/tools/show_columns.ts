// show_columns: the tables a call's paths select, each with the columns its globs select, from the
// lake's catalog (lake.ts). The model reads each table as a header, its comment, then a line per
// column; the View draws the same tables, and the same note when any were left out.

import { DEFINITIONS } from "../definitions";
import {
  countRows,
  type LakeColumn,
  lakePattern,
  matches,
  missed,
  nameMatcher,
  readCatalog,
} from "../lake";
import { defineTool } from "../tool";
import View from "./ShowColumns.svelte";

/** Claude reads 100,000 characters of an answer; the tables stop short of it, for the note. */
const ROOM = 90_000;

export interface Shown {
  /** What the answer says first: entries that named nothing, globs that left tables out, cuts. */
  readonly notes: readonly string[];
  /** The tables the answer gives, in path order, with the columns it gives of each. */
  readonly tables: readonly {
    readonly path: string;
    readonly rows: bigint;
    readonly comment: readonly string[];
    readonly columns: readonly LakeColumn[];
    /** How many columns the table has in all. */
    readonly width: number;
  }[];
}

const en = (n: number | bigint): string => n.toLocaleString("en-US");
const counted = (n: number | bigint, noun: string): string =>
  `${en(n)} ${noun}${n === 1 || n === 1n ? "" : "s"}`;
const next = (args: Record<string, unknown>): string =>
  `Next: show_columns ${JSON.stringify(args)}`;

export default defineTool({
  name: "show_columns",
  input: DEFINITIONS.show_columns.input,
  run: async (args, context) => {
    const catalog = await readCatalog(context);
    const entries = [...new Set(args.tables)];
    const globs = [...new Set(args.columns)];
    const wanted = globs.map(nameMatcher);
    const patterns = entries.map((entry) => ({ entry, pattern: lakePattern(entry).pattern }));
    const selected = catalog.tables.filter(({ names }) =>
      patterns.some(({ pattern }) => matches(pattern, names, true)),
    );
    const unmatched = patterns
      .filter(({ pattern }) => !catalog.tables.some(({ names }) => matches(pattern, names, true)))
      .map(({ entry }) => missed(catalog, entry, "table"));
    if (selected.length === 0) throw new Error(unmatched.join("\n"));
    const kept = selected.flatMap((table) => {
      const columns = table.columns.filter(({ stored }) =>
        wanted.some((glob) => glob.test(stored)),
      );
      return columns.length === 0 ? [] : [{ table, columns }];
    });
    const glob = globs.join(", ");
    const all = await countRows(
      kept.map(({ table, columns }) => ({
        path: table.path,
        comment: table.comment,
        columns,
        width: table.columns.length,
      })),
      context,
    );

    // Each table's text; then as many whole tables as fit, or as many columns of the first as do.
    const columnText = ({ name, type, notNull, comment: [first, ...more] }: LakeColumn): string =>
      [
        `  ${name} ${type}${notNull ? " NOT NULL" : ""}${first === undefined ? "" : ` -- ${first}`}`,
        ...more.map((line) => `      -- ${line}`),
      ].join("\n");
    const head = ({ path, rows, comment, columns, width }: Shown["tables"][number]): string =>
      [
        `${path} (${counted(rows, "row")}, ${columns.length === width ? "" : `${en(columns.length)} of `}${counted(width, "column")})`,
        ...comment.map((line) => `  -- ${line}`),
      ].join("\n");
    const blocks: string[] = [];
    let used = 0;
    for (const table of all) {
      const block = [head(table), ...table.columns.map(columnText)].join("\n");
      if (used + block.length + 2 > ROOM) break;
      blocks.push(block);
      used += block.length + 2;
    }
    const tables: Shown["tables"][number][] = all.slice(0, blocks.length);
    const cuts: string[] = [];
    const first = all[0];
    if (blocks.length === 0 && first !== undefined) {
      // One table too wide for an answer: as many of its columns as fit, and a call for the rest.
      const lines = [head(first)];
      used = lines[0]?.length ?? 0;
      for (const column of first.columns) {
        const line = columnText(column);
        if (used + line.length + 1 > ROOM) break;
        lines.push(line);
        used += line.length + 1;
      }
      const given = first.columns.slice(0, lines.length - 1);
      const rest = first.columns.slice(given.length);
      blocks.push(lines.join("\n"));
      tables.push({ ...first, columns: given });
      cuts.push(
        `${counted(rest.length, "more column")} of ${first.path} did not fit in one answer.\n${next({ tables: [first.path], columns: rest.map(({ name }) => name) })}`,
      );
    }
    const after = all.slice(tables.length);
    if (after.length > 0) {
      cuts.push(
        `${counted(after.length, "more table")} did not fit in one answer.\n${next({ tables: after.map(({ path }) => path), ...(glob === "*" ? {} : { columns: globs }) })}`,
      );
    }
    const notes = [
      ...unmatched,
      ...(kept.length === 0
        ? [`No column of the ${counted(selected.length, "table")} selected matches ${glob}.`]
        : kept.length === selected.length
          ? []
          : [
              `Columns matching ${glob}: in ${en(kept.length)} of ${counted(selected.length, "table")} selected.`,
            ]),
      ...cuts,
    ];
    return { text: [...notes, ...blocks].join("\n\n"), shown: { notes, tables } };
  },
  View,
});
