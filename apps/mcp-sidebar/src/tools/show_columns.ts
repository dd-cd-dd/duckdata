// show_columns: the tables a call's paths select, each with the columns its globs select, from the
// lake's catalog (lake.ts), as data (DEFINITIONS.show_columns.output). The model reads each table
// as a header, its comment, then a line per column; the View draws the same tables, and the same
// note when any were left out.

import type { z } from "zod";
import { DEFINITIONS } from "../definitions";
import { countRows, lakePattern, matches, missed, nameMatcher, readCatalog } from "../lake";
import { defineTool } from "../tool";
import View from "./ShowColumns.svelte";

/** Claude reads 100,000 characters of an answer; the tables stop short of it, for the note. */
const ROOM = 90_000;

export type Shown = z.output<typeof DEFINITIONS.show_columns.output>;
type Table = Shown["tables"][number];

const en = (n: number): string => n.toLocaleString("en-US");
const counted = (n: number, noun: string): string => `${en(n)} ${noun}${n === 1 ? "" : "s"}`;
const next = (args: Record<string, unknown>): string =>
  `Next: show_columns ${JSON.stringify(args)}`;

/** A column as the model reads it: name, type, NOT NULL, then its comment as SQL comments. */
const columnText = ({
  name,
  type,
  not_null,
  comment: [first, ...more],
}: Table["columns"][number]) =>
  [
    `  ${name} ${type}${not_null ? " NOT NULL" : ""}${first === undefined ? "" : ` -- ${first}`}`,
    ...more.map((line) => `      -- ${line}`),
  ].join("\n");
/** A table's header: path, rows, how many of its columns are given, then its comment. */
const head = ({ path, rows, comment, columns, column_count }: Table): string =>
  [
    `${path} (${counted(rows, "row")}, ${columns.length === column_count ? "" : `${en(columns.length)} of `}${counted(column_count, "column")})`,
    ...comment.map((line) => `  -- ${line}`),
  ].join("\n");
const block = (table: Table): string => [head(table), ...table.columns.map(columnText)].join("\n");

/** The answer as the model reads it: the notes, then each table. */
const text = ({ notes, tables }: Shown): string => [...notes, ...tables.map(block)].join("\n\n");

export default defineTool({
  name: "show_columns",
  input: DEFINITIONS.show_columns.input,
  output: DEFINITIONS.show_columns.output,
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
    const all: Table[] = (
      await countRows(
        kept.map(({ table, columns }) => ({
          path: table.path,
          comment: [...table.comment],
          column_count: table.columns.length,
          columns: columns.map(({ name, type, notNull, comment }) => ({
            name,
            type,
            not_null: notNull,
            comment: [...comment],
          })),
        })),
        context,
      )
    ).map(({ rows, ...table }) => ({ ...table, rows: Number(rows) }));

    // As many whole tables as fit, or as many columns of the first as do. A table's JSON is about
    // its text and some keys, so twice the room bounds it too.
    const tables: Table[] = [];
    let used = 0;
    for (const table of all) {
      const size = Math.max(block(table).length, JSON.stringify(table).length / 2) + 2;
      if (used + size > ROOM) break;
      tables.push(table);
      used += size;
    }
    const cuts: string[] = [];
    const first = all[0];
    if (tables.length === 0 && first !== undefined) {
      // One table too wide for an answer: as many of its columns as fit, and a call for the rest.
      used = head(first).length;
      const given: Table["columns"] = [];
      for (const column of first.columns) {
        const size = Math.max(columnText(column).length, JSON.stringify(column).length / 2) + 1;
        if (used + size > ROOM) break;
        given.push(column);
        used += size;
      }
      const rest = first.columns.slice(given.length);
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
    const output = { notes, complete: cuts.length === 0, tables };
    return { output, shown: output };
  },
  text,
  View,
});
