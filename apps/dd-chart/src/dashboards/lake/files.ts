import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../access";
import type { TableStat } from "./lake";

export interface FileStat {
  id: number;
  schema: string;
  layer: string;
  dataset: string;
  table: string;
  bytes: number;
  rows: number;
  color: string;
}

export async function loadFiles(tables: readonly TableStat[]): Promise<FileStat[]> {
  const files = await query<{
    id: Float64;
    schema: Utf8;
    table: Utf8;
    bytes: Float64;
    rows: Float64;
  }>(`with recursive
  s as (select schema_id, parent_schema_id, schema_name from __ducklake_metadata_lake.ducklake_schema where end_snapshot is null),
  tree as (
    select schema_id, schema_name as qual from s where parent_schema_id is null
    union all
    select s.schema_id, tree.qual || '.' || s.schema_name from s join tree on s.parent_schema_id = tree.schema_id
  ),
  t as (select table_id, schema_id, table_name from __ducklake_metadata_lake.ducklake_table where end_snapshot is null)
select f.data_file_id::double as id, tree.qual as schema, t.table_name as "table", f.file_size_bytes::double as bytes, f.record_count::double as rows
from __ducklake_metadata_lake.ducklake_data_file f join t using (table_id) join tree using (schema_id)
where f.end_snapshot is null and f.file_size_bytes > 0`);
  const stats = new Map(tables.map((t) => [`${t.schema}/${t.table}`, t]));
  return files.flatMap((file) => {
    const stat = stats.get(`${file.schema}/${file.table}`);
    return stat ? [{ ...file, layer: stat.layer, dataset: stat.dataset, color: stat.color }] : [];
  });
}
