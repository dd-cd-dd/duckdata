// Pins the duckdb-wasm behaviour that src/worker/engine.ts relies on, using the real engine (the
// Node blocking build of the same pinned package). If an upgrade changes any of this, the worker's
// assumptions are wrong and this file says which.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { type Int32, MessageReader, tableFromIPC, type TypeMap, type Utf8 } from "apache-arrow";
import {
  createDuckDB,
  type DuckDBBindings,
  type DuckDBConnection,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { beforeAll, describe, expect, it } from "vitest";
import { duckdbErrorPrefix, duckdbErrorText, LIMITS } from "../../src/shared/protocol";
import { CLASSIFY_SQL } from "../../src/shared/sql";

const DIST = new URL("../../node_modules/@duckdb/duckdb-wasm/dist/", import.meta.url);

let conn: DuckDBConnection;

beforeAll(async () => {
  const db = await createDuckDB(
    {
      base: {
        mainModule: fileURLToPath(new URL("duckdb-base.wasm", DIST)),
        mainWorker: "",
      },
    },
    new VoidLogger(),
    NODE_RUNTIME,
  );
  await db.instantiate(() => undefined);
  db.open({});
  conn = db.connect();
  conn.query<Record<string, never>>("LOAD json");
  conn.query<Record<string, never>>("create sequence s");
});

/**
 * What CLASSIFY_SQL returns for `sql`: $.error as text, and the unfit functions it calls. The list
 * is joined in SQL: the Node build loads its own CommonJS copy of apache-arrow, so its vectors are
 * not instances of this file's Vector (in the browser bundle there is one copy).
 */
function classified(sql: string): { e: string; volatile: string[] } {
  const table = conn.query<{ e: Utf8; v: Utf8 }>(
    `select e, array_to_string(volatile, ',') v from (${CLASSIFY_SQL(sql)})`,
  );
  const e: unknown = table.getChild("e")?.get(0);
  const v: unknown = table.getChild("v")?.get(0);
  return { e: String(e), volatile: typeof v === "string" && v !== "" ? v.split(",") : [] };
}

/** Run `sql` as the worker does and return every chunk: header, batches, but not the end. */
function streamed(b: DuckDBBindings, c: number, sql: string): Uint8Array[] {
  let header = b.startPendingQuery(c, sql, true);
  while (header === null) {
    header = b.pollPendingQuery(c);
  }
  const chunks = [header];
  for (;;) {
    const chunk = b.fetchQueryResults(c);
    if (chunk !== null && chunk.length === 0) {
      return chunks;
    }
    if (chunk !== null) {
      chunks.push(chunk);
    }
  }
}

/** The worker's row count: skip each message body explicitly, sum record batch lengths. */
function chunkRows(chunk: Uint8Array): number {
  const reader = new MessageReader(chunk);
  let rows = 0;
  for (let message = reader.readMessage(); message !== null; message = reader.readMessage()) {
    reader.readMessageBody(message.bodyLength);
    if (message.isRecordBatch()) {
      rows += message.header().length;
    }
  }
  return rows;
}

const EOS = new Uint8Array([0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0]);

function concat(parts: readonly Uint8Array[]): Uint8Array {
  const all = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const part of parts) {
    all.set(part, at);
    at += part.length;
  }
  return all;
}

function thrownBy(call: () => unknown): string {
  try {
    call();
  } catch (e) {
    return duckdbErrorText(e);
  }
  return "(nothing thrown)";
}

describe("CLASSIFY_SQL", () => {
  it.each(["select 1", "select * from range(10)", "select 1; select 2"])(
    "accepts %s as a cacheable SELECT",
    (sql) => {
      expect(classified(sql)).toEqual({ e: "false", volatile: [] });
    },
  );

  it.each([
    ["select now()", "now"],
    ["select random()", "random"],
    ["select uuid()", "uuid"],
    ["select setseed(0.5)", "setseed"],
    ["select nextval('s')", "nextval"],
    ["select * from read_csv('x.csv')", "read_csv"],
  ])("marks %s volatile because of %s", (sql, name) => {
    expect(classified(sql)).toEqual({ e: "false", volatile: [name] });
  });

  it.each(["create table t(x int)", "set threads=1", "insert into t values (1)", "selec 1"])(
    "marks %s as not a SELECT",
    (sql) => {
      expect(classified(sql).e).not.toBe("false");
    },
  );

  it("never runs what it classifies", () => {
    classified("create table never_created(x int)");
    expect(
      thrownBy(() => conn.query<Record<string, never>>("select * from never_created")),
    ).toMatch(/^Catalog Error: /);
  });
});

describe("pending queries", () => {
  it("throw synchronously on catalog errors", () => {
    const message = conn.useUnsafe((b, c) =>
      thrownBy(() => b.startPendingQuery(c, "select * from nope", true)),
    );
    expect(duckdbErrorPrefix(message)).toEqual({ kind: "prefix", prefix: "Catalog Error" });
  });

  it("report parser errors as JSON, which duckdbErrorText turns into DuckDB's text form", () => {
    const raw = conn.useUnsafe((b, c) => {
      try {
        b.startPendingQuery(c, "selec 1", true);
      } catch (e) {
        return e instanceof Error ? e.message : String(e);
      }
      return "(nothing thrown)";
    });
    expect(raw).toMatch(/^\{"exception_type":"Parser"/);
    const text = duckdbErrorText(new Error(raw));
    expect(text).toBe(
      'Parser Error: syntax error at or near "selec"\n\nLINE 1: selec 1\n        ^^^^^',
    );
    expect(text).toBe(thrownBy(() => conn.query<Record<string, never>>("selec 1")));
    expect(duckdbErrorPrefix(text)).toEqual({ kind: "prefix", prefix: "Parser Error" });
  });

  it("throw exactly 'query was canceled' after cancelPendingQuery, and the connection survives", () => {
    const message = conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select count(*) from range(3000000000)", true);
      expect(header).toBeNull();
      b.cancelPendingQuery(c);
      try {
        while (header === null) {
          header = b.pollPendingQuery(c);
        }
      } catch (e) {
        return duckdbErrorText(e);
      }
      return "(finished)";
    });
    expect(message).toBe("query was canceled");
    expect(conn.query<{ x: Int32 }>("select 42 x").getChild("x")?.get(0)).toBe(42);
  });

  it("return only the last statement's result for multi-statement text", () => {
    const table = conn.query<{ b: Int32 }>("select 1 a; select 2 b");
    expect(table.schema.fields.map((f) => f.name)).toEqual(["b"]);
    expect(table.getChild("b")?.get(0)).toBe(2);
  });
});

describe("result streams", () => {
  it.each([
    ["select 7 x", 1],
    ["select * from range(5000) r", 5000],
  ])("%s: header + chunks + EOS decodes, and the chunk row count matches", (sql, rows) => {
    const chunks = conn.useUnsafe((b, c) => streamed(b, c, sql));
    const table = tableFromIPC<TypeMap>(concat([...chunks, EOS]));
    expect(table.numRows).toBe(rows);
    expect(chunks.slice(1).reduce((n, chunk) => n + chunkRows(chunk), 0)).toBe(rows);
  });

  it("stores 100,352 rows of range(250000) before the row limit stops it", () => {
    const stored = conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select * from range(250000)", true);
      while (header === null) {
        header = b.pollPendingQuery(c);
      }
      let rows = 0;
      while (rows < LIMITS.maxRows) {
        const chunk = b.fetchQueryResults(c);
        rows += chunk === null ? 0 : chunkRows(chunk);
      }
      // Finish the stream so later tests start clean.
      for (let chunk = b.fetchQueryResults(c); chunk === null || chunk.length > 0;) {
        chunk = b.fetchQueryResults(c);
      }
      return rows;
    });
    expect(stored).toBe(100_352);
  });

  it("an abandoned stream blocks the connection until a new pending query is drained", () => {
    conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select * from range(250000)", true);
      while (header === null) {
        header = b.pollPendingQuery(c);
      }
      expect(b.fetchQueryResults(c)?.length).toBeGreaterThan(0);
    });
    expect(thrownBy(() => conn.query<{ x: Int32 }>("select 1 x"))).toMatch(/Resource In Use/);
    // The worker's drain: a new pending query, polled and fetched to its zero-length end.
    conn.useUnsafe((b, c) => {
      let header = b.startPendingQuery(c, "select 1", false);
      while (header === null) {
        header = b.pollPendingQuery(c);
      }
      for (let chunk = b.fetchQueryResults(c); chunk === null || chunk.length > 0;) {
        chunk = b.fetchQueryResults(c);
      }
    });
    expect(conn.query<{ x: Int32 }>("select 1 x").getChild("x")?.get(0)).toBe(1);
    expect(classified("select 1")).toEqual({ e: "false", volatile: [] });
  });
});

describe("the browser blocking build's HTTP runtime", () => {
  it("still URI-encodes header values (duckdb-wasm#2306), which the If-Match fix in engine.ts undoes", () => {
    // When this fails the runtime stopped encoding header values: the fix still passes values
    // through unchanged, but it can then be removed.
    const runtime = readFileSync(new URL("duckdb-browser-blocking.mjs", DIST), "utf8");
    expect(runtime).toMatch(/\.setRequestHeader\(\w+,encodeURI\(UTF8ToString\(\w+\)\)\)/);
  });
});
