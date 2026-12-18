// The lake's catalog as show_tables and show_columns read it, read the same way for both: every
// table by its path, with its comment and columns, names written as SQL must write them, exact row
// counts, and what to say of a path that names nothing. One grammar of lake paths (definitions.ts's
// LakePath), so a name one tool prints, the other tool and SQL take back. No DOM.

import { z } from "zod";
import type { Context } from "./tool";

/** One name of a lake path or a column glob, as definitions.ts's NAME: "quoted" or bare. */
const NAME = /"(?:[^"]|"")+"|[^."\s]+/g;

/** A path as what it matches, name by name: a quoted name as written, a bare one as a glob. */
export type Pattern = readonly (RegExp | "**")[];

/** One name as what it matches: "quoted" as written, bare with * any run and ? one; any case. */
export function nameMatcher(name: string): RegExp {
  const escape = (text: string): string => text.replace(/[\\^$*+?.()|{}[\]]/g, "\\$&");
  const source = name.startsWith('"')
    ? escape(name.slice(1, -1).replaceAll('""', '"'))
    : escape(name).replaceAll("\\*", "[^]*").replaceAll("\\?", "[^]");
  return new RegExp(`^${source}$`, "i");
}

/** A LakePath's names as written, a leading `lake` dropped, and the pattern they make. */
export function lakePattern(path: string): { readonly names: string[]; readonly pattern: Pattern } {
  const written = path.match(NAME) ?? [];
  const names = /^"?lake"?$/i.test(written[0] ?? "") ? written.slice(1) : written;
  return { names, pattern: names.map((name) => (name === "**" ? "**" : nameMatcher(name))) };
}

/** Whether `pattern` matches `names` whole, or, with `under`, a leading run of them (a schema). */
export function matches(pattern: Pattern, names: readonly string[], under: boolean): boolean {
  const [first, ...rest] = pattern;
  if (first === undefined) return under || names.length === 0;
  if (first === "**") {
    return names.some((_, i) => matches(rest, names.slice(i), under)) || matches(rest, [], under);
  }
  const [name, ...more] = names;
  return name !== undefined && first.test(name) && matches(rest, more, under);
}

/** A comment as its lines, blank ones dropped: none for a table or column with no comment. */
const Lines = z
  .string()
  .nullable()
  .transform((text) => (text ?? "").split(/\r?\n/).filter((line) => line.trim() !== ""));

export interface LakeColumn {
  /** As stored, which is what a column glob matches. */
  readonly stored: string;
  /** As SQL writes it: quoted only where it must be. */
  readonly name: string;
  /** DuckDB's name for the type. */
  readonly type: string;
  readonly notNull: boolean;
  readonly comment: readonly string[];
}

export interface LakeTable {
  /** Its path from the top, without `lake`, as stored: ["data", "bls", "ces", "annual"]. */
  readonly names: readonly string[];
  /** As SQL names it: lake.data.bls.ces.annual. */
  readonly path: string;
  readonly comment: readonly string[];
  /** Every column, in the table's order. */
  readonly columns: readonly LakeColumn[];
}

/**
 * Every table of the lake with its comment and columns, by path. `duckdb_tables().schema_name` is
 * only the leaf (`ces` is under both data.bls and raw.bls), so each schema's path is walked down
 * from the top through `parent_schema_oid`. The keywords a name must be quoted to be are DuckDB's
 * reserved ones and those only a type or function may be named. Catalog only: no data is read.
 */
const CATALOG_SQL = `with recursive s(oid, path) as (
  select oid, [schema_name] from duckdb_schemas()
  where database_name = 'lake' and parent_schema_oid is null
  union all
  select c.oid, list_append(s.path, c.schema_name) from duckdb_schemas() c
  join s on c.parent_schema_oid = s.oid where c.database_name = 'lake')
select list_append(s.path, t.table_name) names, t.comment,
  (select coalesce(list({name: column_name, type: data_type, nullable: is_nullable, comment: comment}
    order by column_index), []) from duckdb_columns() c where c.table_oid = t.table_oid) columns,
  (select list(keyword_name) from duckdb_keywords()
    where keyword_category in ('reserved', 'type_function')) keywords
from duckdb_tables() t join s on t.database_name = 'lake' and t.schema_oid = s.oid
order by names`;

const CatalogRow = z.tuple([
  z.array(z.string().min(1)).min(1),
  Lines,
  z.array(z.object({ name: z.string(), type: z.string(), nullable: z.boolean(), comment: Lines })),
  z.array(z.string()),
]);

export interface Catalog {
  readonly tables: readonly LakeTable[];
  /** A name as SQL writes it: as it is if a plain identifier and no keyword, else quoted. */
  readonly quoted: (name: string) => string;
}

/** The lake's tables: one catalog read, no data. */
export async function readCatalog({ query, signal }: Context): Promise<Catalog> {
  const { rows } = await query(CATALOG_SQL, { limit: 100_000, signal });
  const read = rows.map((row) => CatalogRow.parse(row));
  const keywords = new Set(read[0]?.[3]);
  const quoted = (name: string): string =>
    /^[a-z_][a-z0-9_]*$/i.test(name) && !keywords.has(name.toLowerCase())
      ? name
      : `"${name.replaceAll('"', '""')}"`;
  return {
    quoted,
    tables: read.map(([names, comment, columns]) => ({
      names,
      path: ["lake", ...names].map(quoted).join("."),
      comment,
      columns: columns.map(({ name, type, nullable, comment: lines }) => ({
        stored: name,
        name: quoted(name),
        type,
        notNull: !nullable,
        comment: lines,
      })),
    })),
  };
}

/**
 * Each table with its exact `count(*)`. DuckLake answers a bare count(*) from its catalog with
 * deletes subtracted, so no data file is read (dd-mcp's show-tables README has the measurements).
 */
export async function countRows<Table extends { readonly path: string }>(
  tables: readonly Table[],
  { query, signal }: Context,
): Promise<(Table & { readonly rows: bigint })[]> {
  if (tables.length === 0) return [];
  const sql = `select [${tables.map(({ path }) => `(select count(*) from ${path})`).join(", ")}]`;
  const { rows } = await query(sql, { signal });
  const counts = z.tuple([z.array(z.bigint()).length(tables.length)]).parse(rows[0])[0];
  return tables.map((table, i) => {
    const counted = counts[i];
    if (counted === undefined) throw new Error(`${table.path} was not counted`);
    return { ...table, rows: counted };
  });
}

/**
 * The sentence for a path that named no `what` (a schema for show_tables, a table for
 * show_columns), from the deepest part of it that exists: what is under that part, or that the
 * part is a table, with the show_columns call that lists it.
 */
export function missed({ tables, quoted }: Catalog, entry: string, what: string): string {
  const { names, pattern } = lakePattern(entry);
  const globbed = pattern.indexOf("**");
  for (let depth = globbed === -1 ? names.length : globbed; depth >= 0; depth--) {
    const part = pattern.slice(0, depth);
    const table = tables.find((t) => t.names.length === depth && matches(part, t.names, false));
    if (table !== undefined) {
      const below = names.slice(depth);
      const args =
        below.length === 1 ? { tables: [table.path], columns: below } : { tables: [table.path] };
      return `${entry} names no ${what}: ${table.path} is a table.\nNext: show_columns ${JSON.stringify(args)}`;
    }
    const under = [
      ...new Set(
        tables.flatMap(({ names: at }) =>
          at.length > depth && matches(part, at.slice(0, depth), false)
            ? [quoted(at[depth] ?? "")]
            : [],
        ),
      ),
    ].sort();
    if (under.length > 0) {
      const where = depth === 0 ? "the lake" : ["lake", ...names.slice(0, depth)].join(".");
      return `${entry} names no ${what}. Under ${where} are ${under.join(", ")}.`;
    }
  }
  return `${entry} names no ${what}, and the lake has none.`;
}
