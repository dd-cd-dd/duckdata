// SQL text the worker sends to DuckDB, identifier quoting for the tree, and the pure step that
// turns catalog rows into the tree. User text is only ever embedded through sqlString.

import { type CatalogNode, MEMORY_LIMIT_GB } from "./protocol";

/** A SQL string literal: single quotes, with embedded quotes doubled. */
export function sqlString(text: string): string {
  return `'${text.replaceAll("'", "''")}'`;
}

/**
 * An identifier as the user would type it: bare when it is a plain lower-case name that is not a
 * word DuckDB needs quoted (reserved, type_function or column_name keywords), otherwise wrapped in
 * double quotes with embedded quotes doubled. Unreserved words such as data, value, type and year
 * stay bare.
 */
export function quoteIdent(name: string, quoteWords: readonly string[]): string {
  return /^[a-z_][a-z0-9_]*$/.test(name) && !quoteWords.includes(name)
    ? name
    : `"${name.replaceAll('"', '""')}"`;
}

/** A dotted name, e.g. lake.raw.bls.oews.series, with each part quoted as needed. */
export function qualifiedName(path: readonly string[], quoteWords: readonly string[]): string {
  return path.map((part) => quoteIdent(part, quoteWords)).join(".");
}

/**
 * The statements of SQL text, split at each `;` that is outside quotes ('…', E'…', "…",
 * $tag$…$tag$) and comments (-- to the end of the line, and nested block comments), trimmed,
 * without the ones that are empty or only comments. For labels only: the worker runs the text as
 * written, and DuckDB splits it.
 */
export function splitStatements(sql: string): string[] {
  const statements: string[] = [];
  let start = 0;
  let code = false;
  let i = 0;
  const skipTo = (end: number): void => {
    i = end < 0 ? sql.length : end;
  };
  while (i < sql.length) {
    const c = sql.charAt(i);
    if (sql.startsWith("--", i)) {
      skipTo(sql.indexOf("\n", i));
      continue;
    }
    if (sql.startsWith("/*", i)) {
      i = blockCommentEnd(sql, i);
      continue;
    }
    if (c === ";") {
      if (code) {
        statements.push(sql.slice(start, i).trim());
      }
      start = i + 1;
      code = false;
      i += 1;
      continue;
    }
    code ||= !/\s/.test(c);
    if (c === "'" || c === '"') {
      // A doubled quote inside closes the literal and opens the next one: same result. E'…'
      // strings also escape with a backslash.
      const escapes = c === "'" && /[eE]/.test(sql.charAt(i - 1)) && !/\w/.test(sql.charAt(i - 2));
      i += 1;
      while (i < sql.length && sql.charAt(i) !== c) {
        i += escapes && sql.charAt(i) === "\\" ? 2 : 1;
      }
      i += 1;
      continue;
    }
    // A dollar quote opens a token; a $ inside a name (a$b) does not.
    const tag =
      c === "$" && !/\w/.test(sql.charAt(i - 1))
        ? /^\$[A-Za-z_]*\$/.exec(sql.slice(i, i + 64))?.[0]
        : undefined;
    if (tag !== undefined) {
      const end = sql.indexOf(tag, i + tag.length);
      skipTo(end < 0 ? end : end + tag.length);
      continue;
    }
    i += 1;
  }
  if (code) {
    statements.push(sql.slice(start).trim());
  }
  return statements;
}

/** The index just past the (nested) block comment that opens at `start`, or the text's end. */
function blockCommentEnd(sql: string, start: number): number {
  let depth = 0;
  let i = start;
  while (i < sql.length) {
    if (sql.startsWith("/*", i)) {
      depth += 1;
      i += 2;
    } else if (sql.startsWith("*/", i)) {
      depth -= 1;
      i += 2;
      if (depth === 0) {
        return i;
      }
    } else {
      i += 1;
    }
  }
  return i;
}

/** The text from its first code on: leading blanks, `--` comments and block comments skipped. */
export function skipLeadingComments(sql: string): string {
  let i = 0;
  for (;;) {
    while (i < sql.length && /\s/.test(sql.charAt(i))) {
      i += 1;
    }
    if (sql.startsWith("--", i)) {
      const end = sql.indexOf("\n", i);
      i = end < 0 ? sql.length : end + 1;
    } else if (sql.startsWith("/*", i)) {
      i = blockCommentEnd(sql, i);
    } else {
      return sql.slice(i);
    }
  }
}

/**
 * A statement's first line of code, to name it in one line: `-- notes\nselect 1` → `select 1`.
 * Empty for text that is only comments.
 */
export function firstCodeLine(statement: string): string {
  return skipLeadingComments(statement).split("\n", 1)[0] ?? "";
}

/**
 * The statement an EXPLAIN [ANALYZE] [(options)] explains, or "other" for any other text. Plain
 * EXPLAIN runs nothing; EXPLAIN ANALYZE runs the statement, so the worker only treats it as
 * harmless when the explained statement is itself a SELECT.
 */
export function explainedStatement(
  sql: string,
): { kind: "explain"; statement: string } | { kind: "other" } {
  const text = skipLeadingComments(sql);
  const match = /^explain(?:\s+analyze)?(?:\s*\([^()]*\))?\s/i.exec(text);
  return match === null
    ? { kind: "other" }
    : { kind: "explain", statement: text.slice(match[0].length) };
}

// ---------------------------------------------------------------------------------------------
// Boot SQL
// ---------------------------------------------------------------------------------------------

/**
 * Run first. The wasm build spills to `js_buffer://tmp`, which is JS memory inside the worker, with
 * no size cap: an over-limit sort, aggregate or join then grew the tab to 10 GB and the browser
 * killed it without a word. With spilling off, it fails with DuckDB's own "Out of Memory Error"
 * instead, and the engine keeps working.
 */
export const MEMORY_SQL = [
  `SET memory_limit = '${String(MEMORY_LIMIT_GB)}GB'`,
  "SET max_temp_directory_size = '0GB'",
] as const;

/**
 * Loaded explicitly, in this order, before ATTACH; nothing relies on autoloading. ICU is here so
 * that TIMESTAMPTZ casts and arithmetic (`tstz::date`, `tstz - tstz`, date_trunc) work from the
 * first query: autoloaded on demand, they failed or worked depending on what ran earlier.
 */
export const EXTENSIONS = ["httpfs", "ducklake", "json", "icu"] as const;

/**
 * Run after ICU loads. TIMESTAMPTZ values then print in UTC (`+00`) whatever the browser's zone, so
 * DuckDB's own `::varchar` and the console's cells agree.
 */
export const TIMEZONE_SQL = "SET TimeZone = 'UTC'";

/** Attach the published lake read-only, with its data path pointed at <lakeUrl>duckdata/. */
export function attachSql(lakeUrl: string): string {
  return (
    `ATTACH ${sqlString(`ducklake:${lakeUrl}catalog.duckdb`)} AS lake ` +
    `(READ_ONLY, DATA_PATH ${sqlString(`${lakeUrl}duckdata/`)}, OVERRIDE_DATA_PATH true)`
  );
}

/** Columns: sid, st (both varchar). */
export const SNAPSHOT_SQL =
  "select snapshot_id::varchar sid, snapshot_time::varchar st from lake.snapshots() " +
  "order by snapshot_id desc limit 1";

/** Columns: v, s (both varchar). */
export const VERSION_SQL = "select library_version v, source_id s from pragma_version()";

/** Columns: schema_oid varchar, path varchar[]; parents before children. */
export const SCHEMAS_SQL = `with recursive s(oid, path) as (
  select oid, [schema_name] from duckdb_schemas() where database_name = 'lake' and parent_schema_oid is null
  union all
  select c.oid, list_append(s.path, c.schema_name) from duckdb_schemas() c join s on c.parent_schema_oid = s.oid where c.database_name = 'lake')
select oid::varchar schema_oid, path from s order by path`;

/** Columns: schema_oid, table_name, est_rows, column_name, data_type (varchar), is_nullable. */
export const COLUMNS_SQL = `select t.schema_oid::varchar schema_oid, t.table_name, t.estimated_size::varchar est_rows, c.column_name, c.data_type, c.is_nullable
from duckdb_tables() t join duckdb_columns() c on c.table_oid = t.table_oid
where t.database_name = 'lake' order by t.schema_oid, t.table_name, c.column_index`;

/** Columns: keyword_name, keyword_category (both varchar). */
export const KEYWORDS_SQL =
  "select keyword_name, keyword_category from duckdb_keywords() order by 1";

/** duckdb_keywords() categories whose words quoteIdent must quote. */
export const QUOTE_CATEGORIES = ["reserved", "type_function", "column_name"] as const;

/**
 * SQL-standard value functions. They are called without parentheses, so json_serialize_sql writes
 * them as one-part column names, never as functions.
 */
const CLOCK_VALUE_FUNCTIONS = [
  "current_date",
  "current_time",
  "current_timestamp",
  "localtime",
  "localtimestamp",
] as const;

/**
 * Functions that read the clock, by name, because duckdb_functions() does not always say so:
 * current_localtime(stamp) are listed as CONSISTENT, macros have no stability, and ICU's today()
 * and get_current_time() are not listed at all until a call loads ICU.
 */
const CLOCK_FUNCTIONS = [
  "current_localtime",
  "current_localtimestamp",
  "get_current_time",
  "get_current_timestamp",
  "now",
  "pg_conf_load_time",
  "pg_postmaster_start_time",
  "today",
  "transaction_timestamp",
] as const;

/** Table functions that only generate values from their arguments, so they are safe to cache. */
const GENERATING_TABLE_FUNCTIONS = ["range", "generate_series", "unnest", "repeat"] as const;

/** The name `volatile` gives a sample clause with no seed (json_serialize_sql: repeatable false). */
export const SAMPLE_WITHOUT_SEED = "sample (no seed)";

const sqlList = (names: readonly string[]): string => names.map(sqlString).join(", ");

/**
 * Classify user SQL without running it. Columns: e (varchar), et (varchar), n (integer),
 * volatile (varchar[]), outside (varchar[]).
 * - json_serialize_sql (from the json extension) sets $.error to false only when every statement
 *   is a SELECT. et is its $.error_type, '' when there is none: 'parser' means DuckDB's parser
 *   rejected the whole text, so running it runs no statement at all.
 * - n counts the statements when e is false: 0 for text that is only comments.
 * - volatile: what makes the result change between runs. Functions called by name whose
 *   stability is not CONSISTENT (now, random), CLOCK_FUNCTIONS, CLOCK_VALUE_FUNCTIONS found
 *   as one-part column names, and SAMPLE_WITHOUT_SEED for a USING SAMPLE or TABLESAMPLE clause
 *   with no REPEATABLE seed, which draws a new sample on every run.
 * - outside: every table function called in a FROM clause (read_csv, glob, lake.snapshots())
 *   except GENERATING_TABLE_FUNCTIONS, as it may read data outside the lake snapshot. Only
 *   TABLE_FUNCTION nodes have a `function` key, so a scalar that shares a table function's name
 *   (repeat) is never taken for one. Names are not looked up in duckdb_functions(), so a table
 *   function of an extension that is not loaded yet still counts.
 */
export function classifySql(sql: string): string {
  return `with j as (select json_serialize_sql(${sqlString(sql)}) j),
calls as (select lower(unnest(json_extract_string(j, '$..function_name'))) name from j),
bare as (
  select lower(c ->> 0) name from j, unnest(json_extract(j, '$..column_names')) t(c)
  where json_array_length(c) = 1),
from_calls as (select lower(unnest(json_extract_string(j, '$..function.function_name'))) name from j)
select json_extract_string(j, '$.error') e,
  coalesce(json_extract_string(j, '$.error_type'), '') et,
  coalesce(json_array_length(j, '$.statements'), 0)::integer n,
  (select coalesce(list(distinct name order by name), []) from (
     select name from calls
     where name in (${sqlList(CLOCK_FUNCTIONS)})
        or name in (select function_name from duckdb_functions()
                    where function_type in ('scalar', 'aggregate') and stability <> 'CONSISTENT')
     union all
     select name from bare where name in (${sqlList(CLOCK_VALUE_FUNCTIONS)})
     union all
     select ${sqlString(SAMPLE_WITHOUT_SEED)} from j
     where list_contains(json_extract(j, '$..repeatable')::boolean[], false))) volatile,
  (select coalesce(list(distinct name order by name), []) from from_calls
   where name not in (${sqlList(GENERATING_TABLE_FUNCTIONS)})) outside
from j`;
}

// ---------------------------------------------------------------------------------------------
// Catalog tree
// ---------------------------------------------------------------------------------------------

/** One SCHEMAS_SQL row, with DuckDB nulls already ruled out by the caller. */
export interface SchemaRow {
  schema_oid: string;
  path: string[];
}

/** One COLUMNS_SQL row, with DuckDB nulls already ruled out by the caller. */
export interface ColumnRow {
  schema_oid: string;
  table_name: string;
  est_rows: string;
  column_name: string;
  data_type: string;
  is_nullable: boolean;
}

/**
 * Nest schemas by path and tables under their schema. Schemas with no tables (such as the empty
 * main) are kept. Within each schema, child schemas come before tables, each sorted by name in
 * code-unit order; columns keep their row order (COLUMNS_SQL orders them by column_index).
 * Throws if a column row names a schema that SCHEMAS_SQL did not return: the catalog is
 * inconsistent and the tree would be wrong.
 */
export function buildCatalog(
  schemaRows: readonly SchemaRow[],
  columnRows: readonly ColumnRow[],
): CatalogNode[] {
  interface SchemaDraft {
    name: string;
    path: string[];
    schemas: Map<string, SchemaDraft>;
    tables: Map<string, Extract<CatalogNode, { kind: "table" }>>;
  }
  const root: SchemaDraft = { name: "", path: [], schemas: new Map(), tables: new Map() };
  const byOid = new Map<string, SchemaDraft>();
  for (const row of schemaRows) {
    // Walk down the path, creating any parent the rows did not list first.
    let draft = root;
    for (const name of row.path) {
      const existing = draft.schemas.get(name);
      const next: SchemaDraft = existing ?? {
        name,
        path: [...draft.path, name],
        schemas: new Map(),
        tables: new Map(),
      };
      draft.schemas.set(name, next);
      draft = next;
    }
    byOid.set(row.schema_oid, draft);
  }
  for (const row of columnRows) {
    const schema = byOid.get(row.schema_oid);
    if (schema === undefined) {
      throw new Error(
        `catalog inconsistent: table ${row.table_name} is in schema oid ${row.schema_oid}, which duckdb_schemas() did not list`,
      );
    }
    const column = { name: row.column_name, type: row.data_type, nullable: row.is_nullable };
    const table = schema.tables.get(row.table_name);
    if (table === undefined) {
      schema.tables.set(row.table_name, {
        kind: "table",
        name: row.table_name,
        path: [...schema.path, row.table_name],
        estimatedRows: row.est_rows,
        columns: [column],
      });
    } else {
      table.columns.push(column);
    }
  }
  const byName = (a: { name: string }, b: { name: string }): number =>
    a.name < b.name ? -1 : a.name > b.name ? 1 : 0;
  const finish = (draft: SchemaDraft): CatalogNode[] => [
    ...[...draft.schemas.values()].sort(byName).map((child): CatalogNode => ({
      kind: "schema",
      name: child.name,
      path: child.path,
      children: finish(child),
    })),
    ...[...draft.tables.values()].sort(byName),
  ];
  return finish(root);
}
