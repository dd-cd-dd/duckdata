// The real engine for unit tests: the Node blocking build of the pinned duckdb-wasm package.

import { fileURLToPath } from "node:url";
import {
  createDuckDB,
  type DuckDBConnection,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";

export const DIST = new URL("../../node_modules/@duckdb/duckdb-wasm/dist/", import.meta.url);

export async function connect(): Promise<DuckDBConnection> {
  const db = await createDuckDB(
    { base: { mainModule: fileURLToPath(new URL("duckdb-base.wasm", DIST)), mainWorker: "" } },
    new VoidLogger(),
    NODE_RUNTIME,
  );
  await db.instantiate(() => undefined);
  db.open({});
  return db.connect();
}

/** Run `sql` the way the worker does and return the bytes of its .arrows file: header, chunks, EOS. */
export function storedBytes(conn: DuckDBConnection, sql: string): Uint8Array<ArrayBuffer> {
  const chunks = conn.useUnsafe((b, c) => {
    let header = b.startPendingQuery(c, sql, true);
    while (header === null) {
      header = b.pollPendingQuery(c);
    }
    const out = [header];
    for (;;) {
      const chunk = b.fetchQueryResults(c);
      if (chunk !== null && chunk.length === 0) {
        return [...out, new Uint8Array([0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0])];
      }
      if (chunk !== null) {
        out.push(chunk);
      }
    }
  });
  const bytes = new Uint8Array(chunks.reduce((n, chunk) => n + chunk.length, 0));
  let at = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, at);
    at += chunk.length;
  }
  return bytes;
}
