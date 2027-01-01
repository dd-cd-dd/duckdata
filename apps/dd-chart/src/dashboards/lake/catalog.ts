import type { Bool, Float64, Utf8 } from "apache-arrow";
import { LAKE_URL, query } from "../../access";

// The page's two reads, both of the DuckLake catalog alone.

/** A read that is still running, finished, or failed with this message. */
export type Load<T> =
  | { readonly state: "loading" }
  | { readonly state: "ready"; readonly value: T }
  | { readonly state: "failed"; readonly error: string };

/** A top-level column; what a nested one holds is part of its type and its bytes. */
export interface ColumnInfo {
  /** column_id, unique within its table */
  readonly id: number;
  /** 1-based position in the table */
  readonly ordinal: number;
  readonly name: string;
  /** "int64", "varchar[]", "struct(a int32, b varchar)[]" */
  readonly type: string;
  /** false when the column carries a NOT NULL constraint */
  readonly nullable: boolean;
  /** "" when the catalog has no comment on the column */
  readonly comment: string;
  /** Smallest and largest value, as shown: '' for an empty string, "≈ " before one cut short, "—" for none */
  readonly min: string;
  readonly max: string;
  /** Compressed bytes on disk */
  readonly bytes: number;
  /** The share of its values that are null; -1 when not known, as for a nested column */
  readonly nulls: number;
  readonly partitionKey: boolean;
}

export interface Comment {
  /** First line of the catalog comment, "" when there is none */
  readonly headline: string;
  /** The remaining non-blank lines: usage notes */
  readonly notes: readonly string[];
}

export interface CatalogTable {
  /** Qualified schema name, "data.bls.qcew" */
  readonly schema: string;
  readonly name: string;
  readonly rows: number;
  /** Bytes and number of the table's live parquet files */
  readonly bytes: number;
  readonly files: number;
  readonly columns: readonly ColumnInfo[];
  readonly comment: Comment;
}

export interface Catalog {
  /** In schema then name order */
  readonly tables: readonly CatalogTable[];
  /** What compaction aims each file at, where a schema or table sets no target of its own */
  readonly targetFileSize: number;
}

/** One live parquet data file. */
export interface DataFile {
  readonly id: number;
  /** Qualified schema name, "data.bls.qcew" */
  readonly schema: string;
  /** The table's node id, its qualified name */
  readonly table: string;
  readonly bytes: number;
  readonly rows: number;
  readonly rowGroups: number;
  /** Parquet footer size in bytes */
  readonly footer: number;
  /** The file's public URL */
  readonly url: string;
  /** The file's `key=value` partition values joined with " / ", or "" for an unpartitioned table */
  readonly partition: string;
}

const SCHEMA_TREE = `with recursive
  s as (from __ducklake_metadata_lake.ducklake_schema where end_snapshot is null),
  tree as (
    select schema_id, schema_name as qual, path from s where parent_schema_id is null
    union all
    select s.schema_id, tree.qual || '.' || s.schema_name, s.path from s join tree on s.parent_schema_id = tree.schema_id
  )`;

/** Every live table with its size, columns and comment, and the target file size. */
export async function loadCatalog(): Promise<Catalog> {
  const [tables, columns, [target]] = await Promise.all([
    query<{
      id: Float64;
      schema: Utf8;
      name: Utf8;
      rows: Float64;
      bytes: Float64;
      files: Float64;
      comment: Utf8;
    }>(`${SCHEMA_TREE}
select
  t.table_id::double as id,
  tree.qual as schema,
  t.table_name as name,
  coalesce(sum(f.record_count), 0)::double as rows,
  coalesce(sum(f.file_size_bytes), 0)::double as bytes,
  count(f.data_file_id)::double as files,
  coalesce(any_value(g.value), '') as comment
from __ducklake_metadata_lake.ducklake_table t
  join tree using (schema_id)
  left join __ducklake_metadata_lake.ducklake_data_file f
    on f.table_id = t.table_id and f.end_snapshot is null
  left join __ducklake_metadata_lake.ducklake_tag g
    on g.object_id = t.table_id and g.key = 'comment' and g.end_snapshot is null
where t.end_snapshot is null
group by all
order by schema, name`),
    // The stats of a nested column sit on its leaves, up to two levels down: a list's element, or
    // the fields of a list's struct. Numbers are compared as numbers, the rest as text.
    query<{
      table: Float64;
      id: Float64;
      ordinal: Float64;
      name: Utf8;
      type: Utf8;
      nullable: Bool;
      comment: Utf8;
      min: Utf8;
      max: Utf8;
      bytes: Float64;
      nulls: Float64;
      partitionKey: Bool;
    }>(`with
  live as (from __ducklake_metadata_lake.ducklake_column where end_snapshot is null),
  stats as (
    select
      s.table_id,
      coalesce(p.parent_column, c.parent_column, c.column_id) as column_id,
      sum(s.column_size_bytes) as bytes,
      sum(s.null_count) filter (c.parent_column is null) / sum(s.value_count + s.null_count) as nulls,
      arg_min(if(s.min_is_exact, '', '≈ ') || if(s.min_value = '', '''''', s.min_value),
        (if(c.column_type ~ '(int|float|decimal).*', s.min_value, null)::double, s.min_value)
      ) filter (c.parent_column is null) as min,
      arg_max(if(s.max_is_exact, '', '≈ ') || if(s.max_value = '', '''''', s.max_value),
        (if(c.column_type ~ '(int|float|decimal).*', s.max_value, null)::double, s.max_value)
      ) filter (c.parent_column is null) as max
    from __ducklake_metadata_lake.ducklake_file_column_stats s
      join __ducklake_metadata_lake.ducklake_data_file f on f.data_file_id = s.data_file_id and f.end_snapshot is null
      join live c on c.table_id = s.table_id and c.column_id = s.column_id
      left join live p on p.table_id = c.table_id and p.column_id = c.parent_column
    group by all
  ),
  -- What each list holds: its element's type, or the fields of the struct it is.
  lists as (
    select e.table_id, e.parent_column as column_id, coalesce(
      'struct(' || string_agg(k.column_name || ' ' || k.column_type, ', ' order by k.column_order) || ')',
      any_value(e.column_type)) || '[]' as type
    from live e left join live k on k.table_id = e.table_id and k.parent_column = e.column_id
    group by all
  )
select
  c.table_id::double as "table",
  c.column_id::double as id,
  row_number() over (partition by c.table_id order by c.column_order)::double as ordinal,
  c.column_name as name,
  if(c.column_type = 'list', l.type, c.column_type) as type,
  c.nulls_allowed as nullable,
  coalesce(trim(g.value), '') as comment,
  coalesce(s.min, '—') as min,
  coalesce(s.max, '—') as max,
  coalesce(s.bytes, 0)::double as bytes,
  coalesce(s.nulls, -1)::double as nulls,
  (c.table_id, c.column_id) in (
    select (k.table_id, k.column_id)
    from __ducklake_metadata_lake.ducklake_partition_column k
      join __ducklake_metadata_lake.ducklake_partition_info i using (partition_id)
    where i.end_snapshot is null
  ) as "partitionKey"
from live c
  left join lists l on l.table_id = c.table_id and l.column_id = c.column_id
  left join stats s on s.table_id = c.table_id and s.column_id = c.column_id
  left join __ducklake_metadata_lake.ducklake_column_tag g
    on g.table_id = c.table_id and g.column_id = c.column_id and g.key = 'comment' and g.end_snapshot is null
where c.parent_column is null
order by "table", ordinal`),
    query<{ bytes: Float64 }>(`select value::double as bytes
from __ducklake_metadata_lake.ducklake_metadata where key = 'target_file_size' and scope is null`),
  ]);
  return {
    tables: tables.map((t) => {
      const [headline = "", ...notes] = t.comment.split("\n").map((line) => line.trim());
      return {
        ...t,
        columns: columns.filter((c) => c.table === t.id),
        comment: { headline, notes: notes.filter((line) => line !== "") },
      };
    }),
    // Unset, it is DuckLake's own 512 MB.
    targetFileSize: target?.bytes ?? 512e6,
  };
}

let dataFiles: Promise<readonly DataFile[]> | undefined;

/** Every live data file, by table and id. Read once; callers share the promise. */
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
  }>(`${SCHEMA_TREE}
select
  f.data_file_id::double as id,
  tree.qual as schema,
  tree.qual || '.' || t.table_name as "table",
  f.file_size_bytes::double as bytes,
  f.record_count::double as rows,
  coalesce(f.row_group_count, 0)::double as "rowGroups",
  f.footer_size::double as footer,
  '${LAKE_URL}duckdata/' || tree.path || t.path || f.path as url,
  coalesce(string_agg(c.column_name || '=' || coalesce(v.partition_value, 'null'), ' / ' order by v.partition_key_index), '') as "partition"
from __ducklake_metadata_lake.ducklake_data_file f
  join __ducklake_metadata_lake.ducklake_table t on t.table_id = f.table_id and t.end_snapshot is null
  join tree using (schema_id)
  left join __ducklake_metadata_lake.ducklake_file_partition_value v on v.data_file_id = f.data_file_id
  left join __ducklake_metadata_lake.ducklake_partition_column k
    on k.partition_id = f.partition_id and k.partition_key_index = v.partition_key_index
  left join __ducklake_metadata_lake.ducklake_column c
    on c.table_id = k.table_id and c.column_id = k.column_id and c.end_snapshot is null
where f.end_snapshot is null
group by all
order by "table", id`);
  return dataFiles;
}
