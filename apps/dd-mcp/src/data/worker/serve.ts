// What the data worker does with each request, apart from how it gets DuckDB and storage: the
// queue on DuckDB's one connection, kept results and their pages, saves, and drops. worker.ts
// boots the browser engine with OPFS and wires this to the worker's messages; the Node tests boot
// the Node build of the same engine (src/test/fixtures.ts), so all of this runs under vitest.

import type { DuckDBBindings } from "@duckdb/duckdb-wasm/blocking";
import { execute, Failed, failure, Kept, memoryStore, save, type Store } from "../engine";
import {
  type FileInfo,
  type FromWorker,
  type Kind,
  type Replies,
  type RequestOf,
  ToWorker,
} from "../protocol";

/** DuckDB, booted, with its one connection and where it keeps things. */
export interface Engine {
  readonly db: DuckDBBindings;
  readonly conn: number;
  readonly storage: Storage;
}

/** Where kept results and saved files go: OPFS in a browser (worker.ts). */
export interface Storage {
  /** A Store for a query's rows. */
  readonly keep: (name: string) => Promise<Store>;
  /** Register every saved file with DuckDB under its name, as the files are now. */
  readonly register: () => Promise<void>;
  /**
   * Make the saved file `name` with `write`, which has DuckDB write it at the path it is given.
   * The file's lock is taken first (waited for until `signal`) and held meanwhile, and the file is
   * put in place only once it is whole.
   */
  readonly save: <T>(
    name: string,
    signal: AbortSignal,
    write: (path: string) => Promise<T>,
  ) => Promise<{ readonly file: FileInfo; readonly made: T }>;
}

/** Storage where there is no OPFS: rows kept in memory, and no saved files. */
export const noStorage = (why: string): Storage => ({
  keep: () => Promise.resolve(memoryStore()),
  register: () => Promise.resolve(),
  save: () => Promise.reject(new Failed("storage", `OPFS is not available in this view: ${why}`)),
});

/** Start DuckDB for `site`, sending DuckDB's progress estimates (0 to 100) to `progress`. */
export type Boot = (site: string, progress: (percent: number) => void) => Promise<Engine>;

/** The worker's message handler: each request checked, answered once through `send`. */
export function serve(boot: Boot, send: (message: FromWorker) => void): (data: unknown) => void {
  let engine: Promise<Engine> | undefined;
  /** Why DuckDB stopped, once it has trapped: nothing more runs in this worker. */
  let dead: string | undefined;
  /** Queries' kept rows, by the query's request id. */
  const results = new Map<number, Kept>();
  /** Queries and saves not yet finished, by request id: dropping one aborts it. */
  const pending = new Map<number, AbortController>();
  /** DuckDB runs one statement at a time on its one connection; queries and saves wait in turn. */
  let queue: Promise<unknown> = Promise.resolve();
  /** The request DuckDB is running, if any, and when its progress was last sent. */
  let running: number | undefined;
  let told = 0;

  const progress = (percent: number): void => {
    // DuckDB reports -1 where it has no estimate, and many times a second where it has one.
    if (running === undefined || !(percent >= 0) || performance.now() - told < 250) return;
    told = performance.now();
    send({ kind: "progress", id: running, percent: Math.min(percent, 100) });
  };

  const ready = async (): Promise<Engine> => {
    if (engine === undefined) throw new Failed("engine", "the view sent a request before start");
    const current = await engine;
    if (dead !== undefined) throw new Failed("engine", dead);
    return current;
  };

  /**
   * Run `work` in its turn on the connection. A request dropped before its turn never runs; one
   * dropped during it is aborted. Nothing waits in a turn but DuckDB: a save takes its file's
   * lock before it queues, so waiting for another view never holds up this view's queries.
   */
  const inTurn = <T>(
    id: number,
    controller: AbortController,
    work: (engine: Engine, signal: AbortSignal) => Promise<T>,
  ): Promise<T> => {
    const turn = queue.then(async () => {
      if (controller.signal.aborted) throw new Failed("cancelled", "dropped before it ran");
      const current = await ready();
      running = id;
      try {
        return await work(current, controller.signal);
      } catch (error) {
        const said = failure(error);
        if (said.kind === "engine") dead = said.message;
        throw error;
      } finally {
        running = undefined;
      }
    });
    queue = turn.catch(() => undefined);
    return turn;
  };

  /** A request that can be dropped: its controller is known by its id until it settles. */
  const droppable = async <T>(
    id: number,
    work: (controller: AbortController) => Promise<T>,
  ): Promise<T> => {
    const controller = new AbortController();
    pending.set(id, controller);
    try {
      return await work(controller);
    } finally {
      pending.delete(id);
    }
  };

  const handlers: {
    readonly [K in Kind]: (request: RequestOf<K>, id: number) => Promise<Replies[K]>;
  } = {
    start: async ({ site }) => {
      engine ??= boot(site, progress);
      return { version: (await engine).db.getVersion() };
    },
    // Answered with the columns once DuckDB has them; its turn goes on storing rows after that.
    query: ({ sql }, id) =>
      new Promise((resolve, reject) => {
        let answered = false;
        droppable(id, (controller) =>
          inTurn(id, controller, async ({ db, conn, storage }, signal) => {
            await storage.register();
            const kept = new Kept(await storage.keep(`query-${String(id)}`));
            results.set(id, kept);
            try {
              const sink = {
                schema: (bytes: Uint8Array): void => {
                  kept.sink.schema(bytes);
                  answered = true;
                  resolve({ columns: kept.columns });
                },
                chunk: kept.sink.chunk,
              };
              await execute(db, conn, sql, sink, () => signal.aborted);
              kept.end("done");
            } catch (error) {
              // Pages wait no longer, and later ones fail as the query did; its rows are freed.
              kept.end(failure(error));
              kept.close();
              if (!answered) results.delete(id);
              throw error;
            }
          }),
        ).catch(reject);
      }),
    read: ({ query, offset, limit }) => {
      const kept = results.get(query);
      if (kept === undefined) {
        throw new Failed(
          "missing",
          `no query ${String(query)} in this view: dropped, saved, or never run`,
        );
      }
      return kept.page(offset, limit);
    },
    save: ({ from, name }, id) =>
      droppable(id, async (controller) => {
        // A save of a query's rows takes the query over: dropping the save stops the query, and
        // the save frees its rows once written.
        const source: string | Kept =
          typeof from === "string"
            ? from
            : ((): Kept => {
                const kept = results.get(from);
                if (kept === undefined) {
                  throw new Failed("missing", `no query ${String(from)} in this view to save`);
                }
                const query = pending.get(from);
                results.delete(from);
                pending.delete(from);
                controller.signal.addEventListener("abort", () => query?.abort(), { once: true });
                return kept;
              })();
        try {
          const { storage } = await ready();
          const { file, made } = await storage.save(name, controller.signal, (path) =>
            inTurn(id, controller, async ({ db, conn, storage: current }, signal) => {
              // A save of SQL may read saved files, as a query does.
              if (typeof source === "string") await current.register();
              return save(db, conn, source, path, () => signal.aborted);
            }),
          );
          return { file, rows: made };
        } finally {
          if (typeof source !== "string") source.close();
        }
      }),
    drop: ({ request }) => {
      const controller = pending.get(request);
      controller?.abort();
      const kept = results.get(request);
      kept?.close();
      results.delete(request);
      return Promise.resolve(controller !== undefined || kept !== undefined);
    },
  };

  const answer = <K extends Kind>(request: RequestOf<K>, id: number): Promise<Replies[K]> =>
    handlers[request.kind](request, id);

  return (data) => {
    const parsed = ToWorker.safeParse(data);
    if (!parsed.success) {
      const asked = typeof data === "object" && data !== null && "id" in data ? data.id : undefined;
      if (typeof asked === "number") {
        send({
          kind: "reply",
          id: asked,
          ok: false,
          failure: { kind: "request", message: parsed.error.message },
        });
      }
      return;
    }
    const { id, request } = parsed.data;
    // A handler that throws before its first await fails the same way as one that rejects.
    Promise.resolve()
      .then(() => answer(request, id))
      .then(
        (value) => {
          send({ kind: "reply", id, ok: true, value });
        },
        (error: unknown) => {
          const said = failure(error);
          // A file another view is writing, or that was never saved, is missing, not broken storage.
          const missing = error instanceof DOMException && error.name === "NotFoundError";
          send({
            kind: "reply",
            id,
            ok: false,
            failure: missing ? { kind: "missing", message: said.message } : said,
          });
        },
      );
  };
}
