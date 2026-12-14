// The worker's request handling (worker/serve.ts) and the page's client (client.ts), together, in
// Node: each client's Worker is a stand-in whose messages go, structured-cloned as postMessage
// would, to serve() running the Node build of the same duckdb-wasm. What stays for a browser is
// how the worker boots (the engine from the site, the lake through the relay) and OPFS.

import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, test } from "vite-plus/test";
import { z } from "zod";
import { nodeBoot, nodeLake, workers } from "../test/fixtures";
import { LakeError, ROWS_PAGE, scoped, sql } from "./client";
import { Failed } from "./engine";
import type { FromWorker } from "./protocol";
import { type Boot, serve } from "./worker/serve";

const saved = mkdtempSync(join(tmpdir(), "dd-mcp-serve-"));
/** How many workers have booted, and how many boots should fail first. */
const boots = { made: 0, failing: 0 };

/** The Node engine without the lake, saving into `saved`, and failing to start when told to. */
const boot: Boot = async (site, progress) => {
  boots.made++;
  if (boots.failing > 0) {
    boots.failing--;
    throw new Failed("engine", "DuckDB could not start (engine): the test said so");
  }
  return nodeBoot({ lake: false, files: saved })(site, progress);
};

/** A Lake of its own, so each test has its own worker. */
const fresh = (): ReturnType<typeof nodeLake> => nodeLake(boot);

/** How a promise rejects, as a LakeError's kind and message. */
const rejection = (promise: Promise<unknown>): Promise<{ kind: string; message: string }> =>
  promise.then(
    () => ({ kind: "(none)", message: "it did not fail" }),
    (error: unknown) =>
      error instanceof LakeError
        ? { kind: error.kind, message: error.message }
        : { kind: "(not a LakeError)", message: String(error) },
  );

describe("queries", () => {
  test("a query answers with its columns, and its rows are read in pages to the end", async () => {
    const lake = fresh();
    const result = await lake.query("select i, i * 2 twice from range(5000) t(i)");
    expect(result.columns).toEqual([
      { name: "i", type: "BIGINT" },
      { name: "twice", type: "BIGINT" },
    ]);
    expect((await result.read(4998, 10)).rows).toEqual([
      [4998n, 9996n],
      [4999n, 9998n],
    ]);
    const end = await result.read(5000, 10);
    expect(end).toEqual({ rows: [], stored: 5000, done: true });
    expect(await result.release()).toBe(true);
    expect(await rejection(result.read(0, 1))).toMatchObject({ kind: "missing" });
  });

  test("rows() checks each row by name, and refuses repeated column names", async () => {
    const lake = fresh();
    const Row = z.object({ name: z.string(), n: z.bigint() });
    expect(await lake.rows(sql`select ${"it's"} name, 2::bigint n`, Row)).toEqual([
      { name: "it's", n: 2n },
    ]);
    expect(await rejection(lake.rows("select 1 a, 2 a", z.unknown()))).toEqual({
      kind: "request",
      message: "rows() keys each row by column name, and a repeat: alias the columns apart",
    });
  });

  test("DuckDB's message comes back verbatim, and a bad request never reaches the worker", async () => {
    const lake = fresh();
    const said = await rejection(lake.query("select nope"));
    expect(said.kind).toBe("sql");
    expect(said.message).toMatch(/^Binder Error: Referenced column "nope" was not found/);
    expect(await rejection(lake.query("   "))).toMatchObject({ kind: "request" });
    expect(await rejection(lake.save("select 1", "../x.parquet"))).toMatchObject({
      kind: "request",
    });
  });

  test("a query's first page comes back while DuckDB still makes the rest", async () => {
    const lake = fresh();
    const result = await lake.query("select i from range(200000000) t(i)");
    const first = await result.read(0, 2);
    expect(first.rows).toEqual([[0n], [1n]]);
    expect(first.done).toBe(false);
    await result.release();
    expect((await lake.rows("select 7 n", z.object({ n: z.number() })))[0]?.n).toBe(7);
  });
});

test("rows() reads a result of many pages whole, in order", async () => {
  const lake = fresh();
  const n = ROWS_PAGE * 2 + 17;
  const rows = await lake.rows(sql`select i from range(${n}) t(i)`, z.object({ i: z.bigint() }));
  expect(rows).toHaveLength(n);
  expect(rows.every(({ i }, at) => i === BigInt(at))).toBe(true);
});

describe("cancelling", () => {
  test("a signal rejects at once, queued or running, and the connection runs the next query", async () => {
    const lake = fresh();
    const long = new AbortController();
    const running = lake.query("select count(*) from range(100000000000)", {
      signal: long.signal,
    });
    // Queued behind the long query: its signal fires long before that query would end.
    const started = performance.now();
    const queued = await rejection(lake.query("select 1", { signal: AbortSignal.timeout(200) }));
    expect(queued.kind).toBe("cancelled");
    expect(performance.now() - started).toBeLessThan(1500);
    long.abort();
    expect((await rejection(running)).kind).toBe("cancelled");
    expect((await lake.rows("select 2 n", z.object({ n: z.number() })))[0]?.n).toBe(2);
  });

  test("a signal that fires after the columns came back stops the rows", async () => {
    const lake = fresh();
    const stop = new AbortController();
    const result = await lake.query("select i from range(500000000) t(i)", { signal: stop.signal });
    const page = result.read(Number.MAX_SAFE_INTEGER - 1, 1);
    stop.abort();
    expect((await rejection(page)).kind).toBe("cancelled");
    expect(await lake.rows("select 3 n", z.object({ n: z.number() }))).toEqual([{ n: 3 }]);
  });

  test("progress is DuckDB's own estimate while a long query runs", async () => {
    const lake = fresh();
    const seen: number[] = [];
    await lake.rows("select sum(hash(i)) s from range(200000000) t(i)", z.unknown(), {
      progress: (percent) => seen.push(percent),
    });
    expect(seen.length).toBeGreaterThan(0);
    expect(seen.every((percent) => percent >= 0 && percent <= 100)).toBe(true);
  });
});

describe("saves", () => {
  test("a save writes the file whole and says how many rows", async () => {
    const lake = fresh();
    const { file, rows } = await lake.save(
      "select i, 'a;--' s from range(3) t(i); -- the end\n",
      "three.csv",
    );
    expect([file.name, rows]).toEqual(["three.csv", 3]);
    expect(readFileSync(join(saved, "three.csv"), "utf8")).toBe("i,s\n0,a;--\n1,a;--\n2,a;--\n");
  });
});

describe("saving a query's rows", () => {
  test("a result is saved without running it again, and its query is the save's", async () => {
    const lake = fresh();
    const result = await lake.query("select i, i % 7 m from range(30000) t(i)");
    expect((await result.read(0, 2)).rows).toEqual([
      [0n, 0n],
      [1n, 1n],
    ]);
    const { file, rows } = await result.save("kept-30000.parquet");
    expect([file.name, rows]).toEqual(["kept-30000.parquet", 30000]);
    expect(await rejection(result.read(0, 1))).toMatchObject({ kind: "missing" });
    expect(await result.release()).toBe(false);
    const Count = z.object({ n: z.bigint(), s: z.bigint() });
    expect(await lake.rows("select count(*) n, sum(m) s from 'kept-30000.parquet'", Count)).toEqual(
      await lake.rows("select count(*) n, sum(i % 7) s from range(30000) t(i)", Count),
    );
  });

  test("a result of no rows saves as a file of its columns", async () => {
    const lake = fresh();
    const result = await lake.query("select 1::int a, 'x' b where false");
    expect((await result.save("empty.parquet")).rows).toBe(0);
    expect(
      await lake.rows(
        "select column_name c, column_type t from (describe from 'empty.parquet')",
        z.object({ c: z.string(), t: z.string() }),
      ),
    ).toEqual([
      { c: "a", t: "INTEGER" },
      { c: "b", t: "VARCHAR" },
    ]);
  });
});

describe("a call's lake", () => {
  test("every result is released when the call ends, so the next query does not wait", async () => {
    const lake = fresh();
    const call = scoped(lake);
    const result = await call.lake.query("select i from range(10000000000) t(i)");
    expect((await result.read(0, 1)).rows).toEqual([[0n]]);
    call.end();
    const started = performance.now();
    expect(await lake.rows("select 6 n", z.object({ n: z.number() }))).toEqual([{ n: 6 }]);
    expect(performance.now() - started).toBeLessThan(5000);
  });
});

describe("a save waiting for its file's lock", () => {
  /** serve() with a storage whose lock is held until `open`, talked to message by message. */
  const harness = () => {
    const replies = new Map<number, FromWorker>();
    let open = (): void => undefined;
    const held = new Promise<void>((resolve) => (open = resolve));
    const locked: Boot = async (site, progress) => {
      const engine = await nodeBoot({ lake: false, files: saved })(site, progress);
      return {
        ...engine,
        storage: {
          ...engine.storage,
          save: async (name, signal, write) => {
            await new Promise<void>((resolve, reject) => {
              void held.then(resolve);
              signal.addEventListener("abort", () => {
                reject(new DOMException("The request was aborted.", "AbortError"));
              });
            });
            return engine.storage.save(name, signal, write);
          },
        },
      };
    };
    const answer = serve(locked, (message) => {
      if (message.kind === "reply") replies.set(message.id, message);
    });
    const reply = async (id: number): Promise<FromWorker> => {
      for (;;) {
        const got = replies.get(id);
        if (got) return got;
        await new Promise((resolve) => setTimeout(resolve, 5));
      }
    };
    return { answer, reply, open };
  };

  test("does not hold up the view's queries, and a drop stops its wait as cancelled", async () => {
    const { answer, reply, open } = harness();
    answer({ id: 1, request: { kind: "start", site: "https://locked.test/" } });
    answer({ id: 2, request: { kind: "save", from: "select 1 i", name: "locked.parquet" } });
    answer({ id: 3, request: { kind: "query", sql: "select 42 n" } });
    expect(await reply(3)).toMatchObject({ ok: true });
    answer({ id: 4, request: { kind: "drop", request: 2 } });
    expect(await reply(2)).toMatchObject({ ok: false, failure: { kind: "cancelled" } });
    answer({ id: 5, request: { kind: "save", from: "select 1 i", name: "locked.parquet" } });
    open();
    expect(await reply(5)).toMatchObject({ ok: true, value: { rows: 1 } });
  });
});

describe("start-up", () => {
  test("a worker that failed to start is replaced by the next request", async () => {
    const lake = fresh();
    boots.failing = 1;
    const before = boots.made;
    expect(await rejection(lake.query("select 1"))).toEqual({
      kind: "engine",
      message: "DuckDB could not start (engine): the test said so",
    });
    expect(await lake.rows("select 4 n", z.object({ n: z.number() }))).toEqual([{ n: 4 }]);
    expect(boots.made - before).toBe(2);
  });

  test("a query's worker that failed is not replaced to read or release it", async () => {
    const lake = fresh();
    const result = await lake.query("select 1 a");
    const before = boots.made;
    // The worker dies as a Worker does when its script throws.
    workers.at(-1)?.dispatchEvent(new Event("error"));
    await new Promise((resolve) => setTimeout(resolve, 100));
    expect(await rejection(result.read(0, 1))).toMatchObject({ kind: "missing" });
    expect(await result.release()).toBe(false);
    expect(boots.made).toBe(before);
  });
});
