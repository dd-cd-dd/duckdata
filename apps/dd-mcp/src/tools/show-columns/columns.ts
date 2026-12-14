// show_columns's work, with no DOM so the tests reach all of it: the catalog read, which tables
// and columns a call selects, DuckDB's type names taken apart into trees, and the answer's text,
// which stays within what an answer can carry by shortening, then naming, what it leaves out.

import { z } from "zod";
import { countRows, Lines, lakeName, missed, readCatalog } from "../../catalog/catalog";
import { lakePattern, matches, nameMatcher } from "../../catalog/path";
import { type Lake, type Run, sql } from "../../data/client";
import { ANSWER_CHARS, count, counted, next, ONE_ANSWER } from "../../answer";

/**
 * A column's type as DuckDB names it, with every STRUCT and UNION, and a MAP holding one, taken
 * apart: `head` is the type with each such part named by its kind alone (`STRUCT[]`,
 * `MAP(VARCHAR, STRUCT)`), and `fields` are its parts, each a tree of its own. A MAP's parts are
 * its `key` and `value`, as DuckDB stores one. Any other type is its name as is, with no fields.
 */
export interface TypeTree {
  readonly head: string;
  readonly fields: readonly Field[];
}
export interface Field extends TypeTree {
  /** The field's name as DuckDB writes it in the type: quoted where SQL must quote it. */
  readonly name: string;
}

export interface Column {
  /** The name as SQL writes it: quoted only where SQL must quote it. */
  readonly name: string;
  readonly type: TypeTree;
  readonly notNull: boolean;
  /** The comment's lines, blank ones dropped: none for a column with no comment. */
  readonly comment: readonly string[];
}

export interface Table {
  /** As SQL names it: lake.data.bls.ces.annual. */
  readonly path: string;
  /** Its count(*), which DuckLake answers from its catalog (src/catalog/). */
  readonly rows: bigint;
  readonly comment: readonly string[];
  /** The columns the call's `columns` globs select, in the table's order. */
  readonly columns: readonly Column[];
  /** How many columns the table has in all. */
  readonly width: number;
}

export interface Listing {
  /** The tables selected that have a column the globs select, by path. */
  readonly tables: readonly Table[];
  /** A sentence for each `tables` entry that selected no table, naming what is there instead. */
  readonly unmatched: readonly string[];
  /** How many tables the entries selected, before the column globs left out those with none. */
  readonly selected: number;
}

/** `type` (DuckDB's `data_type`) as a TypeTree; one it cannot read is its name, untaken apart. */
export function typeTree(type: string): TypeTree {
  let at = 0;
  const take = (pattern: RegExp): string => {
    const found = pattern.exec(type.slice(at))?.[0];
    if (found === undefined) throw new SyntaxError(`${type} at ${String(at)}`);
    at += found.length;
    return found;
  };
  const tree = (): TypeTree => {
    const kind = /^(STRUCT|UNION|MAP)\(/.exec(type.slice(at))?.[1];
    let read: TypeTree;
    if (kind === "MAP") {
      take(/^MAP\(/);
      const key = tree();
      take(/^, /);
      const value = tree();
      take(/^\)/);
      const nested = key.fields.length + value.fields.length > 0;
      read = {
        head: `MAP(${key.head}, ${value.head})`,
        fields: nested
          ? [
              { name: "key", ...key },
              { name: "value", ...value },
            ]
          : [],
      };
    } else if (kind !== undefined) {
      take(/^\w+\(/);
      const fields: Field[] = [];
      do {
        if (fields.length > 0) take(/^, /);
        const name = take(/^("(?:[^"]|"")*"|[^\s"]+)/);
        take(/^ /);
        fields.push({ name, ...tree() });
      } while (type.startsWith(", ", at));
      take(/^\)/);
      read = { head: kind, fields };
    } else {
      // A name and its own arguments, which may hold commas, parentheses and brackets in quotes:
      // DECIMAL(18,2), ENUM('a, b', 'c)'), TIMESTAMP WITH TIME ZONE. It ends at a comma, a closing
      // parenthesis or an opening bracket outside them.
      let depth = 0;
      let quoted = false;
      let end = at;
      for (; end < type.length; end++) {
        const char = type[end];
        if (quoted && char === "'") {
          if (type[end + 1] === "'") end++;
          else quoted = false;
        } else if (quoted) continue;
        else if (char === "'") quoted = true;
        else if (char === "(") depth++;
        else if (char === ")" && depth > 0) depth--;
        else if (depth === 0 && (char === "," || char === ")" || char === "[")) break;
      }
      if (end === at) throw new SyntaxError(`${type} at ${String(at)}`);
      read = { head: type.slice(at, end), fields: [] };
      at = end;
    }
    while (type.startsWith("[", at)) read = { ...read, head: read.head + take(/^\[\d*\]/) };
    return read;
  };
  try {
    const read = tree();
    return at === type.length ? read : { head: type, fields: [] };
  } catch {
    return { head: type, fields: [] };
  }
}

const CatalogColumns = z.object({
  table: z.bigint(),
  columns: z.array(
    z.object({ name: z.string(), type: z.string(), nullable: z.boolean(), comment: Lines }),
  ),
});

/** The tables `tables` selects, each with the columns `columns` selects, from the lake's catalog. */
export async function readListing(
  lake: Lake,
  input: { readonly tables: readonly string[]; readonly columns: readonly string[] },
  run: Run,
): Promise<Listing> {
  const catalog = await readCatalog(lake, run);
  const entries = input.tables.map((entry) => ({ entry, ...lakePattern(entry), used: false }));
  const chosen = catalog.tables.filter(({ names }) => {
    const by = entries.filter(({ pattern }) => matches(pattern, names, true));
    for (const entry of by) entry.used = true;
    return by.length > 0;
  });
  const columns = new Map(
    chosen.length === 0
      ? []
      : (
          await lake.rows(
            sql`select table_oid "table", list({name: column_name, type: data_type,
                  nullable: is_nullable, comment: comment} order by column_index) columns
                from duckdb_columns()
                where database_name = 'lake'
                  and table_oid in (select unnest(${chosen.map(({ oid }) => oid)}))
                group by table_oid`,
            CatalogColumns,
            run,
          )
        ).map(({ table, columns: all }) => [table, all]),
  );
  const wanted = input.columns.map(nameMatcher);
  const kept = chosen.flatMap(({ oid, names, comment }) => {
    const all = columns.get(oid) ?? [];
    const picked = all.filter(({ name }) => wanted.some((glob) => glob.test(name)));
    return picked.length === 0 && all.length > 0 ? [] : [{ oid, names, comment, all, picked }];
  });
  const counts = await countRows(lake, kept, run);
  return {
    tables: kept.map(({ oid, names, comment, all, picked }) => {
      const rows = counts.get(oid);
      if (rows === undefined) throw new Error(`${lakeName(catalog, names)} was not counted`);
      return {
        path: lakeName(catalog, names),
        rows,
        comment,
        width: all.length,
        columns: picked.map(({ name, type, nullable, comment: lines }) => ({
          name: catalog.quoted(name),
          type: typeTree(type),
          notNull: !nullable,
          comment: lines,
        })),
      };
    }),
    unmatched: entries
      .filter(({ used }) => !used)
      .map(({ entry }) => missed(catalog, entry, "table")),
    selected: chosen.length,
  };
}

/**
 * A table as the agent reads it: a header and its comment, then each column with its fields. Brief,
 * it is the comment's first line only and no column's comment.
 */
function tableText(
  { path, rows, comment, columns, width }: Table,
  brief: boolean,
): { readonly head: string; readonly columns: readonly string[] } {
  const fieldLines = (fields: readonly Field[], indent: string): string[] =>
    fields.flatMap(({ name, head, fields: inner }) => [
      `${indent}${name} ${head}`,
      ...fieldLines(inner, `${indent}  `),
    ]);
  const some = columns.length === width ? "" : `${count(columns.length)} of `;
  return {
    head: [
      `${path} (${counted(rows, "row")}, ${some}${counted(width, "column")})`,
      ...(brief ? comment.slice(0, 1) : comment).map((line) => `  -- ${line}`),
    ].join("\n"),
    columns: columns.map(({ name, type, notNull, comment: [first, ...more] }) =>
      [
        `  ${name} ${type.head}${notNull ? " NOT NULL" : ""}${brief || first === undefined ? "" : ` -- ${first}`}`,
        ...(brief ? [] : more.map((line) => `      -- ${line}`)),
        ...fieldLines(type.fields, "    "),
      ].join("\n"),
    ),
  };
}

/**
 * How much of a listing an answer holds: the first `full` tables with every comment, then up to
 * `listed` brief (each column's name and type, and the table comment's first line), then `cut`
 * columns of the next table, brief. The answer names the tables after those.
 */
export interface Fit {
  readonly full: number;
  readonly listed: number;
  readonly cut: number;
}

/**
 * What the agent reads, within ANSWER_CHARS, which is all of an answer that reaches the agent: a
 * note first when anything is missing, then the tables. Every table goes in whole if they fit. If
 * not, the tables from the end go in brief, then the tables from the end are left for another
 * call, then (for a first table that alone is too wide) its columns from the end are. The note
 * says what was left out each way, with the call that gets it.
 */
export function listingText(
  { tables, unmatched, selected }: Listing,
  globs: readonly string[],
): { readonly text: string; readonly fit: Fit } {
  const matching = globs.join(", ");
  const selection =
    selected === 0
      ? []
      : tables.length === 0
        ? [`No column of the ${counted(selected, "table")} selected matches ${matching}.`]
        : matching === "*"
          ? []
          : [
              `Columns matching ${matching}: in ${count(tables.length)} of ${counted(selected, "table")} selected.`,
            ];
  const blocks = tables.map((table) => ({
    full: tableText(table, false),
    brief: tableText(table, true),
  }));
  const whole = ({ head: top, columns }: { head: string; columns: readonly string[] }): string =>
    [top, ...columns].join("\n");
  const fullText = blocks.map(({ full }) => whole(full));
  const briefText = blocks.map(({ brief }) => whole(brief));
  const parts = ({ full, listed, cut }: Fit): string[] => {
    const partial = tables[listed];
    const block = blocks[listed]?.brief;
    const brief = tables.slice(full, cut > 0 ? listed + 1 : listed).map(({ path }) => path);
    const [first, last] = [brief.at(0), brief.at(-1)];
    const after = tables.slice(cut > 0 ? listed + 1 : listed).map(({ path }) => path);
    const note = [
      ...unmatched,
      ...selection,
      ...(first === undefined || last === undefined
        ? []
        : [
            `${count(full)} of ${counted(tables.length, "table")} fit whole in ${ONE_ANSWER}; ${brief.length === 1 ? `${first} is` : `the next ${count(brief.length)}, ${first} to ${last}, are`} brief: no column comments, and the table comment's first line only.\n${next("show_columns", { tables: brief })}`,
          ]),
      ...(cut > 0 && partial !== undefined
        ? [
            `${counted(partial.columns.length - cut, "more column")} of ${partial.path} did not fit.\n${next(
              "show_columns",
              {
                tables: [partial.path],
                columns: partial.columns.slice(cut).map(({ name }) => name),
              },
            )}`,
          ]
        : []),
      ...(after.length > 0
        ? [
            `${counted(after.length, "more table")} did not fit.\n${next("show_columns", { tables: after })}`,
          ]
        : []),
    ].join("\n");
    return [
      note,
      ...fullText.slice(0, full),
      ...briefText.slice(full, listed),
      ...(cut > 0 && block !== undefined
        ? [whole({ ...block, columns: block.columns.slice(0, cut) })]
        : []),
    ].filter((part) => part !== "");
  };
  const fits = (fit: Fit): boolean =>
    parts(fit).reduce((length, part) => length + part.length + 2, -2) <= ANSWER_CHARS;
  let fit: Fit = { full: tables.length, listed: tables.length, cut: 0 };
  while (fit.full > 0 && !fits(fit)) fit = { ...fit, full: fit.full - 1 };
  while (fit.listed > 0 && !fits(fit)) fit = { ...fit, listed: fit.listed - 1 };
  if (fit.listed === 0) {
    // Not even the first table fits, brief: the most of its columns that do, by halving, as a
    // column adds more to the answer as a line than its name takes off the note naming the rest.
    let [low, high] = [0, tables[0]?.columns.length ?? 0];
    while (low < high) {
      const mid = Math.ceil((low + high) / 2);
      if (fits({ full: 0, listed: 0, cut: mid })) low = mid;
      else high = mid - 1;
    }
    fit = { full: 0, listed: 0, cut: low };
  }
  return { text: parts(fit).join("\n\n"), fit };
}
