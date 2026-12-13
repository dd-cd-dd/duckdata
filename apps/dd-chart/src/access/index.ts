import {
  AsyncDuckDB,
  DuckDBDataProtocol,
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
    // The catalog whole, in one request while the engine starts: DuckDB alone reads it 256 KB at a
    // time, one request after another. `no-cache` revalidates it, so a repeat visit gets a 304.
    const catalog = fetch(`${LAKE_URL}catalog.duckdb`, { cache: "no-cache" }).then((response) => {
      if (!response.ok) throw new Error(`catalog.duckdb: HTTP ${String(response.status)}`);
      return response.blob();
    });
    const db = new AsyncDuckDB(new VoidLogger(), new Worker(workerUrl));
    await db.instantiate(
      `https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@${PACKAGE_VERSION}/dist/duckdb-base.wasm`,
    );
    const conn = await db.connect();
    // LOAD fetches one extension at a time; fetched together first, each LOAD reads the HTTP cache.
    const repository = `https://extensions.duckdb.org/${await db.getVersion()}/wasm_eh/`;
    await Promise.all(
      ["httpfs", "ducklake", "parquet", "json", "icu"].map((name) =>
        fetch(`${repository}${name}.duckdb_extension.wasm`)
          .then((response) => response.arrayBuffer())
          .catch(() => undefined),
      ),
    );
    await conn.query(
      `LOAD httpfs; LOAD ducklake; LOAD parquet; LOAD json; LOAD icu; SET TimeZone = 'UTC'`,
    );
    await db.registerFileHandle(
      "catalog.duckdb",
      await catalog,
      DuckDBDataProtocol.BROWSER_FILEREADER,
      true,
    );
    await conn.query(`ATTACH 'ducklake:catalog.duckdb' AS lake
      (READ_ONLY, DATA_PATH '${LAKE_URL}duckdata/', OVERRIDE_DATA_PATH true)`);
    return conn;
  })();
  return connection;
}

export type Row<T extends TypeMap> = { [K in string & keyof T]: T[K]["TValue"] };

export async function query<T extends TypeMap>(sql: string): Promise<Row<T>[]> {
  const table = await (await connect()).query<T>(sql);
  return table.batches.flatMap((batch) => batch.toArray().map((row) => row.toJSON()));
}
