import type { TypeMap } from "apache-arrow";
import { query, type Row } from "../../access";

let queue: Promise<unknown> = Promise.resolve();

/**
 * Runs queries that read whole columns of `observations` one after another, in the order asked.
 * The first fetches its columns (the date columns are about 7 MB); the next finds them in DuckDB's
 * file cache. Side by side, duckdb-wasm interleaves them and each fetches its own copy.
 */
export function scan<T extends TypeMap>(sql: string): Promise<Row<T>[]> {
  const run = queue.then(() => query<T>(sql));
  queue = run.catch(() => undefined);
  return run;
}
