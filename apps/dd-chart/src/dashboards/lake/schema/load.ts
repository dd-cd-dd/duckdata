import type { Float64 } from "apache-arrow";
import { query } from "../../../access";

// The explorer's one read of its own: per-column storage, from the catalog's per-file column stats.
// Nullable catalog columns are coalesced in SQL, so a runtime null never hides behind a `number`.

export interface ColumnStorage {
  /** Compressed bytes on disk, summed over the table's live files */
  readonly bytes: number;
  readonly nulls: number;
  /** Nulls plus non-null values: the table's row count for a flat column */
  readonly values: number;
}
/** Keyed by `${String(tableId)}:${String(columnId)}` (see storageKey). */
export type Storage = ReadonlyMap<string, ColumnStorage>;

/** A read that is still running, finished, or failed with this message. */
export type Load<T> =
  | { readonly state: "loading" }
  | { readonly state: "ready"; readonly value: T }
  | { readonly state: "failed"; readonly error: string };

export const storageKey = (tableId: number, columnId: number): string =>
  `${String(tableId)}:${String(columnId)}`;

let storage: Promise<Storage> | undefined;

/**
 * Per-column storage of every file-backed table, summed over its live files. A list column's
 * stats sit on its `element` child, so they are rolled up to the top-level column. Read once.
 */
export function loadStorage(): Promise<Storage> {
  storage ??= query<{
    table: Float64;
    id: Float64;
    bytes: Float64;
    nulls: Float64;
    values: Float64;
  }>(
    `select
  s.table_id::double as "table",
  coalesce(c.parent_column, c.column_id)::double as id,
  coalesce(sum(s.column_size_bytes), 0)::double as bytes,
  coalesce(sum(s.null_count), 0)::double as nulls,
  coalesce(sum(s.value_count + s.null_count), 0)::double as "values"
from __ducklake_metadata_lake.ducklake_file_column_stats s
  join __ducklake_metadata_lake.ducklake_data_file f on f.data_file_id = s.data_file_id and f.end_snapshot is null
  join __ducklake_metadata_lake.ducklake_column c on c.table_id = s.table_id and c.column_id = s.column_id and c.end_snapshot is null
group by all`,
  ).then(
    (rows): Storage =>
      new Map(
        rows.map((r) => [
          storageKey(r.table, r.id),
          { bytes: r.bytes, nulls: r.nulls, values: r.values },
        ]),
      ),
  );
  return storage;
}
