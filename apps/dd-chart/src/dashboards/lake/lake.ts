import type { Float64, Utf8 } from "apache-arrow";
import { LAKE_URL, query } from "../../access";
import { plotly } from "../../palette";

export interface TableStat {
  schema: string;
  layer: string;
  dataset: string;
  table: string;
  files: number;
  rows: number;
  bytes: number;
  sample: string;
  color: string;
}

export type TableRatio = TableStat & { compressed: number; uncompressed: number; ratio: number };

export async function loadTables(): Promise<TableStat[]> {
  const rows = await query<{
    schema: Utf8;
    layer: Utf8;
    dataset: Utf8;
    table: Utf8;
    files: Float64;
    rows: Float64;
    bytes: Float64;
    sample: Utf8;
  }>(`with recursive
  s as (select schema_id, parent_schema_id, schema_name, path from __ducklake_metadata_lake.ducklake_schema where end_snapshot is null),
  tree as (
    select schema_id, schema_name as qual, path from s where parent_schema_id is null
    union all
    select s.schema_id, tree.qual || '.' || s.schema_name, s.path from s join tree on s.parent_schema_id = tree.schema_id
  ),
  t as (select table_id, schema_id, table_name, path from __ducklake_metadata_lake.ducklake_table where end_snapshot is null),
  f as (select table_id, path, record_count, file_size_bytes from __ducklake_metadata_lake.ducklake_data_file where end_snapshot is null)
select
  tree.qual as schema,
  split_part(tree.qual, '.', 1) as layer,
  tree.qual[strlen(split_part(tree.qual, '.', 1)) + 2:] as dataset,
  t.table_name as "table",
  count(*)::double as files,
  sum(f.record_count)::double as rows,
  sum(f.file_size_bytes)::double as bytes,
  '${LAKE_URL}duckdata/' || any_value(tree.path) || any_value(t.path) || arg_max(f.path, f.file_size_bytes) as sample
from t join tree using (schema_id) join f using (table_id)
group by tree.qual, t.table_name
order by bytes desc`);
  const datasets = [...new Set(rows.map((row) => row.dataset))].sort();
  return rows.map((row) => ({
    ...row,
    color:
      plotly.categorical[datasets.indexOf(row.dataset) % plotly.categorical.length] ??
      plotly.categorical[0],
  }));
}

export async function loadRatios(tables: readonly TableStat[]): Promise<TableRatio[]> {
  const footers = await query<{ sample: Utf8; compressed: Float64; uncompressed: Float64 }>(
    `select file_name as sample, sum(total_compressed_size)::double as compressed, sum(total_uncompressed_size)::double as uncompressed
from parquet_metadata([${tables.map((t) => `'${t.sample}'`).join(", ")}])
group by file_name`,
  );
  const bySample = new Map(footers.map((footer) => [footer.sample, footer]));
  return tables.flatMap((table) => {
    const footer = bySample.get(table.sample);
    return footer ? [{ ...table, ...footer, ratio: footer.uncompressed / footer.compressed }] : [];
  });
}

const byteUnits = ["B", "KB", "MB", "GB", "TB"] as const;
const significant = new Intl.NumberFormat("en", { maximumSignificantDigits: 3 });

/** Decimal bytes to three significant figures: 1 KB, 12.3 MB, 1.05 GB. */
export function formatBytes(bytes: number): string {
  const unit = Math.max(
    0,
    Math.min(Math.floor(Math.log10(bytes) / 3 + 1e-9), byteUnits.length - 1),
  );
  return `${significant.format(bytes / 1000 ** unit)} ${byteUnits[unit] ?? "B"}`;
}

/** Powers of ten from the decade at or below `min` to the decade at or above `max`. */
export function decades(min: number, max: number): number[] {
  const [lo, hi] = [Math.floor(Math.log10(min)), Math.ceil(Math.log10(max))];
  return Array.from({ length: hi - lo + 1 }, (_, i) => 10 ** (lo + i));
}
