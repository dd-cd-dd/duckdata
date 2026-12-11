import {
  AsyncDuckDB,
  PACKAGE_VERSION,
  VoidLogger,
  type AsyncDuckDBConnection,
} from "@duckdb/duckdb-wasm";
import workerUrl from "@duckdb/duckdb-wasm/dist/duckdb-browser-base.worker.js?url";
import type { TypeMap } from "apache-arrow";

export const LAKE_URL = "https://lake.mallard.fish/";

let connection: Promise<AsyncDuckDBConnection> | undefined;

export function connect(): Promise<AsyncDuckDBConnection> {
  connection ??= (async () => {
    const db = new AsyncDuckDB(new VoidLogger(), new Worker(workerUrl));
    await db.instantiate(
      `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${PACKAGE_VERSION}/dist/duckdb-base.wasm`,
    );
    const conn = await db.connect();
    for (const extension of ["httpfs", "ducklake", "json", "icu"]) {
      await conn.query(`LOAD ${extension}`);
    }
    await conn.query("SET TimeZone = 'UTC'");
    await conn.query(
      `ATTACH 'ducklake:${LAKE_URL}catalog.duckdb' AS lake ` +
        `(READ_ONLY, DATA_PATH '${LAKE_URL}duckdata/', OVERRIDE_DATA_PATH true)`,
    );
    return conn;
  })();
  return connection;
}

export type Row<T extends TypeMap> = { [K in string & keyof T]: T[K]["TValue"] };

export async function query<T extends TypeMap>(sql: string): Promise<Row<T>[]> {
  const table = await (await connect()).query<T>(sql);
  return table.batches.flatMap((batch) => batch.toArray().map((row) => row.toJSON()));
}
