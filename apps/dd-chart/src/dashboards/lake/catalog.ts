import type { Bool, Float64, Utf8 } from "apache-arrow";
import { LAKE_URL, query } from "../../access";

// The page's catalog reads, from the DuckLake catalog alone. Nullable catalog columns are coalesced
// in SQL ("" or 0), so a runtime null can never hide behind a `string` or `number`.

export interface ColumnInfo {
  /** column_id, unique within its table */
  readonly id: number;
  /** 1-based position in the table */
  readonly ordinal: number;
  readonly name: string;
  /** "int64", "varchar[]", "struct(a int32, b varchar)"… nested types are folded into their parent */
  readonly type: string;
  readonly nested: boolean;
  /** false when the column carries a NOT NULL constraint */
  readonly nullable: boolean;
  /** "" when the catalog has no comment on the column */
  readonly comment: string;
  /** Smallest and largest value the catalog records for the column */
  readonly min: Stat;
  readonly max: Stat;
  /** Whether the catalog says the column holds a null: all a table inlined in the catalog has */
  readonly hasNulls: "yes" | "no" | "unknown";
  readonly partitionKey: boolean;
}

/**
 * A min or max from ducklake_table_column_stats. "none" is a missing stat; a value may be the empty
 * string (the data holds ''), and is inexact when DuckLake stored a truncated bound.
 */
export type Stat =
  | { readonly kind: "none" }
  | { readonly kind: "value"; readonly text: string; readonly exact: boolean };

export interface Comment {
  /** First line of the catalog comment, "" when there is none */
  readonly headline: string;
  /** The remaining non-blank lines: usage notes */
  readonly notes: readonly string[];
}

/** A node with no catalog comment. */
export const NO_COMMENT: Comment = { headline: "", notes: [] };

export interface CatalogTable extends Comment {
  readonly id: number;
  /** Qualified schema name, "data.bls.qcew" */
  readonly schema: string;
  readonly name: string;
  /** The catalog's record count, inlined rows included */
  readonly rows: number;
  /** Bytes of the table's live parquet files; 0 when its rows are inlined in the catalog */
  readonly bytes: number;
  /** Live parquet files; 0 when its rows are inlined in the catalog */
  readonly files: number;
  readonly columns: readonly ColumnInfo[];
}

export interface Catalog {
  readonly tables: readonly CatalogTable[];
  /** Comments on schemas, by qualified schema name */
  readonly schemaNotes: ReadonlyMap<string, Comment>;
  /** The lake's target_file_size: what compaction aims each file at (DuckLake's 512 MB default) */
  readonly targetFileSize: number;
  /** The latest snapshot's time, "2026-12-11T01:53:28Z", or "" when the catalog has none */
  readonly snapshot: string;
}

/** One live parquet data file, as the catalog records it. */
export interface DataFile {
  readonly id: number;
  /** Qualified schema name; the table's node id is `${schema}.${table}` */
  readonly schema: string;
  /** The table's name */
  readonly table: string;
  readonly bytes: number;
  readonly rows: number;
  readonly rowGroups: number;
  /** Parquet footer size in bytes, 0 when the catalog does not record it */
  readonly footer: number;
  /** The file's public URL */
  readonly url: string;
  /** The file's `key=value` partition values joined with " / ", or "" for an unpartitioned table */
  readonly partition: string;
}

const SCHEMA_TREE = `with recursive
  s as (select schema_id, parent_schema_id, schema_name, coalesce(path, '') as path from __ducklake_metadata_lake.ducklake_schema where end_snapshot is null),
  tree as (
    select schema_id, schema_name as qual, path from s where parent_schema_id is null
    union all
    select s.schema_id, tree.qual || '.' || s.schema_name, s.path from s join tree on s.parent_schema_id = tree.schema_id
  )`;

function parseComment(comment: string): Comment {
  const [headline = "", ...rest] = comment.split(/\r?\n/);
  return { headline: headline.trim(), notes: rest.map((l) => l.trim()).filter((l) => l !== "") };
}

let catalog: Promise<Catalog> | undefined;

/**
 * The page's one gating read: every live table (inlined ones included) with its rows, files, bytes,
 * columns and comment, the schema comments, the target file size and the latest snapshot time.
 * Read once per page; every caller shares the promise.
 */
export function loadCatalog(): Promise<Catalog> {
  catalog ??= readCatalog();
  return catalog;
}

async function readCatalog(): Promise<Catalog> {
  const [tables, columns, schemaComments, [settings]] = await Promise.all([
    query<{
      id: Float64;
      schema: Utf8;
      table: Utf8;
      rows: Float64;
      bytes: Float64;
      files: Float64;
      comment: Utf8;
    }>(`${SCHEMA_TREE}
select
  t.table_id::double as id,
  tree.qual as schema,
  t.table_name as "table",
  coalesce(st.record_count, 0)::double as rows,
  coalesce(f.bytes, 0)::double as bytes,
  coalesce(f.files, 0)::double as files,
  coalesce(g.value, '') as comment
from __ducklake_metadata_lake.ducklake_table t
  join tree using (schema_id)
  left join __ducklake_metadata_lake.ducklake_table_stats st using (table_id)
  left join (
    select table_id, count(*) as files, sum(file_size_bytes) as bytes
    from __ducklake_metadata_lake.ducklake_data_file where end_snapshot is null group by table_id
  ) f using (table_id)
  left join __ducklake_metadata_lake.ducklake_tag g
    on g.object_id = t.table_id and g.key = 'comment' and g.end_snapshot is null
where t.end_snapshot is null
order by schema, "table"`),
    query<{
      table: Float64;
      id: Float64;
      name: Utf8;
      type: Utf8;
      nested: Bool;
      nullable: Bool;
      comment: Utf8;
      min: Utf8;
      max: Utf8;
      has_min: Bool;
      has_max: Bool;
      min_exact: Bool;
      max_exact: Bool;
      has_nulls: Utf8;
      partition_key: Bool;
    }>(`select
  c.table_id::double as "table",
  c.column_id::double as id,
  c.column_name as name,
  case c.column_type
    when 'list' then any_value(e.column_type) || '[]'
    when 'struct' then 'struct(' || string_agg(e.column_name || ' ' || e.column_type, ', ' order by e.column_order) || ')'
    when 'map' then 'map(' || string_agg(e.column_type, ', ' order by e.column_order) || ')'
    else c.column_type
  end as type,
  c.column_type in ('list', 'struct', 'map') as nested,
  coalesce(c.nulls_allowed, true) as nullable,
  coalesce(any_value(g.value), '') as comment,
  coalesce(any_value(cs.min_value), '') as min,
  coalesce(any_value(cs.max_value), '') as max,
  any_value(cs.min_value) is not null as has_min,
  any_value(cs.max_value) is not null as has_max,
  coalesce(any_value(cs.min_is_exact), true) as min_exact,
  coalesce(any_value(cs.max_is_exact), true) as max_exact,
  case any_value(cs.contains_null) when true then 'yes' when false then 'no' else 'unknown' end as has_nulls,
  exists (
    select 1
    from __ducklake_metadata_lake.ducklake_partition_column p
      join __ducklake_metadata_lake.ducklake_partition_info i
        on i.partition_id = p.partition_id and i.table_id = p.table_id and i.end_snapshot is null
    where p.table_id = c.table_id and p.column_id = c.column_id
  ) as partition_key
from __ducklake_metadata_lake.ducklake_column c
  join __ducklake_metadata_lake.ducklake_table t on t.table_id = c.table_id and t.end_snapshot is null
  left join __ducklake_metadata_lake.ducklake_column e
    on e.table_id = c.table_id and e.parent_column = c.column_id and e.end_snapshot is null
  left join __ducklake_metadata_lake.ducklake_column_tag g
    on g.table_id = c.table_id and g.column_id = c.column_id and g.key = 'comment' and g.end_snapshot is null
  left join __ducklake_metadata_lake.ducklake_table_column_stats cs
    on cs.table_id = c.table_id and cs.column_id = c.column_id
where c.end_snapshot is null and c.parent_column is null
group by c.table_id, c.column_id, c.column_order, c.column_name, c.column_type, c.nulls_allowed
order by c.table_id, c.column_order`),
    query<{ schema: Utf8; comment: Utf8 }>(`${SCHEMA_TREE}
select tree.qual as schema, coalesce(g.value, '') as comment
from tree join __ducklake_metadata_lake.ducklake_tag g
  on g.object_id = tree.schema_id and g.key = 'comment' and g.end_snapshot is null`),
    query<{ target: Float64; snapshot: Utf8 }>(`select
  coalesce((select value::double from __ducklake_metadata_lake.ducklake_metadata
    where key = 'target_file_size' and scope is null), 512e6)::double as target,
  coalesce((select strftime(max(snapshot_time), '%Y-%m-%dT%H:%M:%SZ')
    from __ducklake_metadata_lake.ducklake_snapshot), '') as snapshot`),
  ]);
  if (!settings) throw new Error("reading the target file size and snapshot returned no row");

  const byTable = new Map<number, ColumnInfo[]>();
  for (const c of columns) {
    const list = byTable.get(c.table) ?? [];
    list.push({
      id: c.id,
      ordinal: list.length + 1,
      name: c.name,
      type: c.type,
      nested: c.nested,
      nullable: c.nullable,
      comment: c.comment.trim(),
      min: c.has_min ? { kind: "value", text: c.min, exact: c.min_exact } : { kind: "none" },
      max: c.has_max ? { kind: "value", text: c.max, exact: c.max_exact } : { kind: "none" },
      hasNulls: c.has_nulls === "yes" ? "yes" : c.has_nulls === "no" ? "no" : "unknown",
      partitionKey: c.partition_key,
    });
    byTable.set(c.table, list);
  }
  return {
    tables: tables.map((t) => ({
      id: t.id,
      schema: t.schema,
      name: t.table,
      rows: t.rows,
      bytes: t.bytes,
      files: t.files,
      columns: byTable.get(t.id) ?? [],
      ...parseComment(t.comment),
    })),
    schemaNotes: new Map(schemaComments.map((s) => [s.schema, parseComment(s.comment)])),
    targetFileSize: settings.target,
    snapshot: settings.snapshot,
  };
}

let dataFiles: Promise<readonly DataFile[]> | undefined;

/**
 * The page's one per-file read: every live data file with its size, rows, row groups, footer size,
 * URL and partition values, ordered by schema, table and id. Read once; callers share the promise.
 */
export function loadDataFiles(): Promise<readonly DataFile[]> {
  dataFiles ??= query<{
    id: Float64;
    schema: Utf8;
    table: Utf8;
    bytes: Float64;
    rows: Float64;
    rowGroups: Float64;
    footer: Float64;
    url: Utf8;
    partition: Utf8;
  }>(`${SCHEMA_TREE},
  t as (select table_id, schema_id, table_name, coalesce(path, '') as path from __ducklake_metadata_lake.ducklake_table where end_snapshot is null),
  p as (
    select v.data_file_id, string_agg(
      coalesce(case when k.transform = 'identity' then c.column_name
        else k.transform || '(' || c.column_name || ')' end || '=', '') || coalesce(v.partition_value, 'null'),
      ' / ' order by v.partition_key_index) as part
    from __ducklake_metadata_lake.ducklake_file_partition_value v
    join __ducklake_metadata_lake.ducklake_data_file f on f.data_file_id = v.data_file_id
    left join __ducklake_metadata_lake.ducklake_partition_column k
      on k.partition_id = f.partition_id and k.partition_key_index = v.partition_key_index
    left join __ducklake_metadata_lake.ducklake_column c
      on c.table_id = k.table_id and c.column_id = k.column_id and c.end_snapshot is null
    group by v.data_file_id
  )
select
  f.data_file_id::double as id,
  tree.qual as schema,
  t.table_name as "table",
  coalesce(f.file_size_bytes, 0)::double as bytes,
  coalesce(f.record_count, 0)::double as rows,
  coalesce(f.row_group_count, 0)::double as "rowGroups",
  coalesce(f.footer_size, 0)::double as footer,
  '${LAKE_URL}duckdata/' || tree.path || t.path || coalesce(f.path, '') as url,
  coalesce(p.part, '') as "partition"
from __ducklake_metadata_lake.ducklake_data_file f join t using (table_id) join tree using (schema_id) left join p using (data_file_id)
where f.end_snapshot is null
order by schema, "table", id`);
  return dataFiles;
}
