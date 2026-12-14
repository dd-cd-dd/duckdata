// What show_tables and show_columns read of the lake's catalog, read the same way for both: every
// schema and table by its path, names written as SQL must write them, exact row counts, and what
// to say of a path that names nothing. No DOM, so the tools' tests reach it in Node.

import { z } from "zod";
import { type Lake, type Run } from "../data/client";
import { SaveName } from "../data/protocol";
import { next } from "../answer";
import { lakePattern, matches } from "./path";

/** A comment as its lines, blank ones dropped; none for a table or column nobody commented on. */
export const Lines = z
  .string()
  .nullable()
  .transform((text) => (text ?? "").split(/\r?\n/).filter((line) => line.trim() !== ""));

/**
 * Every schema of the lake, top schemas first and each before its children, with the tables it
 * holds itself. `duckdb_tables().schema_name` is only the leaf (`ces` is under both `data.bls` and
 * `raw.bls`), so each schema's path is walked down from the top through `parent_schema_oid`, and
 * tables are joined on the schema's oid.
 */
export const CATALOG_SQL = `with recursive s(oid, path) as (
  select oid, [schema_name] from duckdb_schemas()
  where database_name = 'lake' and parent_schema_oid is null
  union all
  select c.oid, list_append(s.path, c.schema_name) from duckdb_schemas() c
  join s on c.parent_schema_oid = s.oid where c.database_name = 'lake')
select s.path, coalesce(list({oid: t.table_oid, name: t.table_name, comment: t.comment}
  order by t.table_name) filter (where t.table_name is not null), []) tables
from s left join duckdb_tables() t on t.database_name = 'lake' and t.schema_oid = s.oid
group by s.path order by s.path`;

/** One row of CATALOG_SQL: a schema's path from the top of the lake, and its own tables. */
export const CatalogRow = z.object({
  path: z.array(z.string().min(1)).min(1),
  tables: z.array(z.object({ oid: z.bigint(), name: z.string().min(1), comment: Lines })),
});
export type CatalogRow = z.output<typeof CatalogRow>;

/** A table by its path from the top (`["data", "bls", "ces", "annual"]`), without `lake`. */
export interface CatalogTable {
  readonly oid: bigint;
  readonly names: readonly string[];
  readonly comment: readonly string[];
}

export interface Catalog {
  readonly schemas: readonly CatalogRow[];
  readonly tables: readonly CatalogTable[];
  /** A name as SQL writes it: as it is if a plain identifier and no keyword, else quoted. */
  readonly quoted: (name: string) => string;
}

/**
 * The keywords a name must be quoted to be: DuckDB's reserved ones and those only a type or a
 * function may be named (`select`, `inner`, `left`), as in PostgreSQL's grammar it follows.
 */
const KEYWORDS_SQL = `select keyword_name keyword from duckdb_keywords()
  where keyword_category in ('reserved', 'type_function')`;

/** The lake's catalog: two reads, no scan. */
export async function readCatalog(lake: Lake, run: Run): Promise<Catalog> {
  const keywords = new Set(
    (await lake.rows(KEYWORDS_SQL, z.object({ keyword: z.string() }), run)).map((k) => k.keyword),
  );
  const schemas = await lake.rows(CATALOG_SQL, CatalogRow, run);
  return {
    schemas,
    tables: schemas.flatMap(({ path, tables }) =>
      tables.map(({ oid, name, comment }) => ({ oid, names: [...path, name], comment })),
    ),
    quoted: (name) =>
      /^[a-z_][a-z0-9_]*$/i.test(name) && !keywords.has(name.toLowerCase())
        ? name
        : `"${name.replaceAll('"', '""')}"`,
  };
}

/** A schema's or table's full name, as SQL and both tools take it: `lake.data.bls.ces.annual`. */
export const lakeName = (catalog: Catalog, names: readonly string[]): string =>
  ["lake", ...names].map(catalog.quoted).join(".");

/**
 * Each table's `count(*)`, by oid. DuckLake answers a bare count(*) from its catalog with deletes
 * subtracted (the plan is one constant row), so no data file is read, but each table is looked up
 * in the catalog, so only the tables an answer shows are counted (show_tables' README has the
 * measurements). DuckLake's own `estimated_size` would cost nothing but ignores deleted rows.
 */
export async function countRows(
  lake: Lake,
  tables: readonly CatalogTable[],
  run: Run,
): Promise<Map<bigint, bigint>> {
  if (tables.length === 0) return new Map();
  const quote = (name: string): string => `"${name.replaceAll('"', '""')}"`;
  const counts = await lake.rows(
    tables
      .map(
        ({ oid, names }) =>
          `select ${String(oid)}::bigint oid, (select count(*) from ${["lake", ...names].map(quote).join(".")}) "rows"`,
      )
      .join("\nunion all\n"),
    z.object({ oid: z.bigint(), rows: z.bigint() }),
    run,
  );
  return new Map(counts.map(({ oid, rows }) => [oid, rows]));
}

/**
 * The sentence for a path that named no `what` (a schema for show_tables, a table for
 * show_columns), from the deepest part of it that exists: what is under that part, or that the
 * part is a table, whose columns show_columns gives. A saved file's name is pointed at run_sql.
 */
export function missed(catalog: Catalog, path: string, what: "schema" | "table"): string {
  if (SaveName.safeParse(path).success) {
    return `${path} is a saved file, not a lake ${what}.\n${next("run_sql", { sql: `describe from '${path}'` })}`;
  }
  const { names, pattern } = lakePattern(path);
  const nodes = [
    ...catalog.schemas.map((schema) => schema.path),
    ...catalog.tables.map((t) => t.names),
  ];
  const globbed = pattern.indexOf("**");
  for (let depth = globbed === -1 ? names.length : globbed; depth >= 0; depth--) {
    const part = pattern.slice(0, depth);
    const table = catalog.tables.find(
      (t) => t.names.length === depth && matches(part, t.names, false),
    );
    if (table !== undefined && depth > 0) {
      const name = lakeName(catalog, table.names);
      const below = names.slice(depth);
      return `${depth === names.length ? `${path} is a table, not a ${what}` : `${path} names no ${what}: ${name} is a table`}.\n${next(
        "show_columns",
        below.length === 1 ? { tables: [name], columns: below } : { tables: [name] },
      )}`;
    }
    const under = [
      ...new Set(
        nodes.flatMap((at) =>
          at.length > depth && matches(part, at.slice(0, depth), false)
            ? [catalog.quoted(at[depth] ?? "")]
            : [],
        ),
      ),
    ].sort();
    if (under.length > 0) {
      const where = depth === 0 ? "the lake" : ["lake", ...names.slice(0, depth)].join(".");
      return `${path} names no ${what}. Under ${where} are ${under.join(", ")}.`;
    }
  }
  return `${path} names no ${what}, and the lake has none.`;
}
