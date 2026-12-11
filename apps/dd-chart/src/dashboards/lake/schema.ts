import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../access";

export interface ColumnInfo {
  schema: string;
  table: string;
  id: number;
  /** column_id of the enclosing struct/list/map column, or -1 for a top-level column. */
  parent: number;
  name: string;
  type: string;
}

/** Live columns of every live table, with nested columns pointing at their parent via `parent`. */
export function loadColumns(): Promise<ColumnInfo[]> {
  return query<{
    schema: Utf8;
    table: Utf8;
    id: Float64;
    parent: Float64;
    name: Utf8;
    type: Utf8;
  }>(`with recursive
  s as (select schema_id, parent_schema_id, schema_name from __ducklake_metadata_lake.ducklake_schema where end_snapshot is null),
  tree as (
    select schema_id, schema_name as qual from s where parent_schema_id is null
    union all
    select s.schema_id, tree.qual || '.' || s.schema_name from s join tree on s.parent_schema_id = tree.schema_id
  )
select
  tree.qual as schema,
  t.table_name as "table",
  c.column_id::double as id,
  coalesce(c.parent_column, -1)::double as parent,
  c.column_name as name,
  c.column_type as type
from __ducklake_metadata_lake.ducklake_column c
  join __ducklake_metadata_lake.ducklake_table t on t.table_id = c.table_id and t.end_snapshot is null
  join tree on tree.schema_id = t.schema_id
where c.end_snapshot is null
order by tree.qual, t.table_name, c.column_order`);
}
