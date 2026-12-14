// The page's side of the data layer: what a tool's run() calls. SQL goes to one worker per page,
// started on first use, so a tool that never touches the lake (ls_docs, grep_docs) never loads
// DuckDB. Saved files are listed, opened, written and deleted here, on the page, through OPFS's
// own async API: none of that needs DuckDB, so none of it waits for the engine or for a query.

import { type Readable, writable } from "svelte/store";
import { z } from "zod";
import {
  type Column,
  type Failure,
  type FileInfo,
  FileName,
  FromWorker,
  type Kind,
  OPFS,
  type Page,
  type Replies,
  ReplyOf,
  type RequestOf,
  type Step,
  ToWorker,
} from "./protocol";
// Bundled on its own under assets/; the page starts it from a blob: (start(), below).
import workerUrl from "./worker/worker.ts?worker&url";

/** A request that failed, with the worker's Failure: DuckDB's own message for a `sql` one. */
export class LakeError extends Error {
  constructor(
    readonly kind: Failure["kind"],
    message: string,
  ) {
    super(message);
    this.name = "LakeError";
  }
}

/** Where the worker is: what a view shows while a tool waits on it. */
export type Status =
  | { readonly state: "idle" }
  | { readonly state: "starting"; readonly step: Step }
  | { readonly state: "ready"; readonly version: string }
  | { readonly state: "failed"; readonly message: string };

/** A query's result, its rows stored in the worker as DuckDB makes them. */
export interface Result {
  readonly columns: readonly Column[];
  /**
   * Rows `offset` to `offset + limit`, once they are stored or the query has ended: fewer only at
   * the end. `done` says whether the query has finished, and then `stored` is its whole count.
   */
  readonly read: (offset: number, limit: number) => Promise<Page>;
  /** Stop the query if it is still running, and free its rows. Whether there was anything. */
  readonly release: () => Promise<boolean>;
  /**
   * Write every row of this result into the saved file `name` (.parquet, .csv or .json), without
   * running the query again: it waits for the query's last row. The save takes the query over,
   * so read what you need first; from then on this result reads and releases nothing, and the
   * save's signal stops both. The rows pass through a table in DuckDB's memory, so a result
   * bigger than that fails with DuckDB's Out of Memory error, where `Lake.save` of the SQL would not.
   */
  readonly save: (name: string, run?: Run) => Promise<Replies["save"]>;
}

/**
 * How a query or save runs. Its signal (an app tool's time limit, a Stop button) rejects the call
 * at once with a `cancelled` LakeError and stops DuckDB at its next step; for a query, a signal
 * that fires after the columns came back stops the rest of its rows.
 */
export interface Run {
  readonly signal?: AbortSignal;
  /** DuckDB's own estimate of how far it has got, 0 to 100, at most four times a second. */
  readonly progress?: (percent: number) => void;
}

export interface Lake {
  readonly status: Readable<Status>;
  /** Run SQL against the lake and the saved files. Resolves with the columns; read rows in pages. */
  readonly query: (sql: string, run?: Run) => Promise<Result>;
  /** Run one query into a saved file, `name.parquet` (or .csv, .json), replacing any by that name. */
  readonly save: (sql: string, name: string, run?: Run) => Promise<Replies["save"]>;
  /**
   * Every row of `sql` as an object by column name, each checked by `row`. Read in pages of
   * ROWS_PAGE, so no one message carries a whole result; meant for results a tool takes whole.
   */
  readonly rows: <T>(sql: string, row: z.ZodType<T>, run?: Run) => Promise<T[]>;
  /**
   * The saved files, by name, and the names a save, write or delete anywhere in this origin
   * (another view's too) is changing now: such a file appears, is replaced or goes when it ends.
   */
  readonly files: () => Promise<{
    readonly files: readonly FileInfo[];
    readonly changing: readonly string[];
  }>;
  /** A saved file as a File snapshot: slice or stream it rather than load it whole. */
  readonly open: (name: string) => Promise<File>;
  /** Save bytes the page made (a chart's SVG, say) under `name`, replacing any by that name. */
  readonly write: (name: string, data: Blob) => Promise<FileInfo>;
  /** Delete a saved file. Whether there was one. */
  readonly remove: (name: string) => Promise<boolean>;
}

/** A value `sql` can put in SQL as a literal. */
export type Literal = null | boolean | number | bigint | string | readonly Literal[];

const literal = (value: Literal): string =>
  value === null
    ? "NULL"
    : typeof value === "string"
      ? `'${value.replaceAll("'", "''")}'`
      : typeof value === "number"
        ? Number.isFinite(value)
          ? String(value)
          : `'${String(value)}'::DOUBLE`
        : typeof value === "bigint" || typeof value === "boolean"
          ? String(value)
          : `[${value.map(literal).join(", ")}]`;

/**
 * SQL with values put in as literals, quoted as DuckDB reads them:
 * sql`from duckdb_tables() where schema_name = ${name}`. Values only, never identifiers.
 */
export const sql = (strings: TemplateStringsArray, ...values: readonly Literal[]): string =>
  strings.reduce((text, part, i) => `${text}${literal(values[i - 1] ?? null)}${part}`);

/** OPFS's directory of saved files, or a `storage` LakeError saying why this view has none. */
async function savedFiles(): Promise<FileSystemDirectoryHandle> {
  // A frame on an opaque origin has neither, rather than one that refuses.
  if (!("storage" in navigator) || !("locks" in navigator)) {
    throw new LakeError(
      "storage",
      "OPFS is not available in this view: this frame has no origin of its own to keep files under (an opaque origin)",
    );
  }
  try {
    const root = await navigator.storage.getDirectory();
    const home = await root.getDirectoryHandle(OPFS.home, { create: true });
    return await home.getDirectoryHandle(OPFS.files, { create: true });
  } catch (error) {
    throw refusal(error);
  }
}

/**
 * What OPFS threw, as a LakeError: `missing` for the file `name` that is not there, else
 * `storage`, in the browser's words.
 */
const refusal = (error: unknown, name?: string): LakeError =>
  error instanceof LakeError
    ? error
    : name !== undefined && error instanceof DOMException && error.name === "NotFoundError"
      ? new LakeError("missing", `no saved file ${name}`)
      : new LakeError(
          "storage",
          error instanceof Error ? `${error.name}: ${error.message}` : String(error),
        );

/** Work on one saved file: its name checked, and the per-name lock held if `lock` (it changes it). */
async function onFile<T>(
  name: string,
  lock: boolean,
  work: (files: FileSystemDirectoryHandle, name: string) => Promise<T>,
): Promise<T> {
  const checked = FileName.safeParse(name);
  if (!checked.success) throw new LakeError("request", z.prettifyError(checked.error));
  const files = await savedFiles();
  try {
    return lock
      ? await navigator.locks.request(`${OPFS.fileLock}${checked.data}`, () =>
          work(files, checked.data),
        )
      : await work(files, checked.data);
  } catch (error) {
    throw refusal(error, checked.data);
  }
}

const infoOf = (file: File, name: string): FileInfo => ({
  name,
  bytes: file.size,
  modified: file.lastModified,
});

/** How many rows rows() asks for at a time: it bounds one message, not what is read. */
export const ROWS_PAGE = 10_000;

/** A Lake for `site`, its worker started by the first query or save. The view makes one. */
export function openLake(site: URL): Lake {
  const status = writable<Status>({ state: "idle" });
  const waiting = new Map<
    number,
    {
      readonly settle: (value: unknown) => void;
      readonly fail: (error: LakeError) => void;
      readonly progress?: (percent: number) => void;
    }
  >();
  let sent = 0;
  /** The worker, once something asked for it; cleared when it fails, so the next request starts another. */
  let worker: Promise<Worker> | undefined;
  /** The worker the page talks to now, once it has been made. */
  let live: Worker | undefined;

  /**
   * Worker `failed` has failed: if it is still the page's, every request waiting on it fails too,
   * and the next request starts a new one. A failure from one already replaced changes nothing.
   */
  const reset = (failed: Worker, error: LakeError): void => {
    failed.terminate();
    if (failed !== live) return;
    live = undefined;
    worker = undefined;
    status.set({ state: "failed", message: error.message });
    for (const { fail } of waiting.values()) fail(error);
    waiting.clear();
  };

  /** Send one request to a running worker; its reply is checked against what that kind answers. */
  const post = <K extends Kind>(
    current: Worker,
    id: number,
    request: RequestOf<K>,
    run: Run,
  ): Promise<Replies[K]> =>
    new Promise<Replies[K]>((resolve, reject) => {
      // Aborted while the worker started: never sent.
      if (run.signal?.aborted) {
        reject(new LakeError("cancelled", `${request.kind} was cancelled`));
        return;
      }
      const abort = (): void => {
        waiting.delete(id);
        reject(new LakeError("cancelled", `${request.kind} was cancelled`));
        current.postMessage({ id: ++sent, request: { kind: "drop", request: id } });
      };
      run.signal?.addEventListener("abort", abort, { once: true });
      const done = (): void => run.signal?.removeEventListener("abort", abort);
      waiting.set(id, {
        settle: (value) => {
          done();
          const parsed = ReplyOf[request.kind].safeParse(value);
          if (parsed.success) resolve(parsed.data);
          else {
            const said = z.prettifyError(parsed.error);
            reject(new LakeError("engine", `the worker answered ${request.kind} with ${said}`));
          }
        },
        fail: (error) => {
          done();
          reject(error);
        },
        ...(run.progress ? { progress: run.progress } : {}),
      });
      current.postMessage({ id, request });
    });

  /**
   * Start the worker. A Worker runs only a script of the page's own origin or a blob:, and the
   * view runs on the host's sandbox origin, whose policy lets a worker load nothing from the site
   * (Claude's is `worker-src 'self' blob:`, so a blob that imports the module is refused too). So
   * the worker's bundle, one classic script that imports nothing, is fetched as text (connect-src,
   * which the site is declared for) and started from a blob:. Under `vp dev` the page is the site,
   * and the module, which imports others, starts from its URL. A refusal of the host's policy on
   * the way is named in the failure.
   */
  const start = async (): Promise<Worker> => {
    const refused: string[] = [];
    const note = (event: SecurityPolicyViolationEvent): void => {
      refused.push(`${event.blockedURI} (${event.effectiveDirective})`);
    };
    document.addEventListener("securitypolicyviolation", note);
    // Absolute in a build (Vite's base is the site); root-relative under `vp dev`, from this module.
    const module = new URL(workerUrl, import.meta.url);
    const failed = async (cause: string): Promise<LakeError> => {
      // A refusal is reported as an event of its own, after the failure it causes: wait for it.
      await new Promise((resolve) => setTimeout(resolve, 50));
      document.removeEventListener("securitypolicyviolation", note);
      return new LakeError(
        "engine",
        refused.length > 0
          ? `The data worker did not start: this host's sandbox policy refused ${refused.join(", ")}.`
          : `The data worker did not start: ${cause}.`,
      );
    };
    let made: Worker;
    try {
      let url = module.href;
      if (module.origin !== location.origin) {
        const bundle = await fetch(module);
        if (!bundle.ok) {
          throw new Error(`${module.href} answered ${String(bundle.status)} ${bundle.statusText}`);
        }
        url = URL.createObjectURL(new Blob([await bundle.text()], { type: "text/javascript" }));
      }
      // Built, the bundle is a classic script (vite.config.ts); under `vp dev` it is a module.
      made = new Worker(url, {
        type: import.meta.env.DEV ? "module" : "classic",
        name: "duckdata",
      });
      live = made;
    } catch (error) {
      const said = await failed(error instanceof Error ? error.message : String(error));
      status.set({ state: "failed", message: said.message });
      throw said;
    }
    made.addEventListener("error", (event) => {
      event.preventDefault();
      void failed(event.message || `${module.href} did not run`).then((error) => {
        reset(made, error);
      });
    });
    made.addEventListener("message", (event) => {
      const parsed = FromWorker.safeParse(event.data);
      if (!parsed.success) return;
      const message = parsed.data;
      if (message.kind === "step") {
        status.set({ state: "starting", step: message.step });
        return;
      }
      const waiter = waiting.get(message.id);
      if (message.kind === "progress") {
        waiter?.progress?.(message.percent);
        return;
      }
      waiting.delete(message.id);
      if (message.ok) {
        waiter?.settle(message.value);
        return;
      }
      const error = new LakeError(message.failure.kind, message.failure.message);
      waiter?.fail(error);
      // DuckDB could not start, or trapped: this worker runs nothing more.
      if (message.failure.kind === "engine") reset(made, error);
    });
    post(made, ++sent, { kind: "start", site: site.href }, {}).then(
      ({ version }) => {
        document.removeEventListener("securitypolicyviolation", note);
        status.set({ state: "ready", version });
      },
      () => {
        document.removeEventListener("securitypolicyviolation", note);
      },
    );
    return made;
  };

  /**
   * Check a request, start the worker if there is none, and send it. A request about a query
   * names the worker that ran it (`holder`), and is not sent to another: a worker that replaced a
   * failed one has no such query, and must not be started just to hear so.
   */
  const ask = async <K extends Kind>(
    request: RequestOf<K>,
    run: Run = {},
    id = ++sent,
    holder?: Worker,
  ): Promise<Replies[K]> => {
    const checked = ToWorker.safeParse({ id, request });
    if (!checked.success) throw new LakeError("request", z.prettifyError(checked.error));
    if (run.signal?.aborted) throw new LakeError("cancelled", `${request.kind} was cancelled`);
    if (holder !== undefined && holder !== live) {
      throw new LakeError("missing", "the worker that ran this query has failed; run it again");
    }
    worker ??= start();
    const current = await worker.catch((error: unknown) => {
      worker = undefined;
      throw error;
    });
    return post(current, id, request, run);
  };

  const query = async (text: string, run: Run = {}): Promise<Result> => {
    const id = ++sent;
    const { columns } = await ask({ kind: "query", sql: text }, run, id);
    const holder = live;
    const release = (): Promise<boolean> =>
      holder === live
        ? ask({ kind: "drop", request: id }, {}, ++sent, holder)
        : Promise.resolve(false);
    run.signal?.addEventListener("abort", () => void release().catch(() => undefined), {
      once: true,
    });
    return {
      columns,
      read: (offset, limit) => ask({ kind: "read", query: id, offset, limit }, {}, ++sent, holder),
      release,
      save: (name, saving = {}) => ask({ kind: "save", from: id, name }, saving, ++sent, holder),
    };
  };

  const lake: Lake = {
    status: { subscribe: status.subscribe },
    query,
    save: (text, name, run) => ask({ kind: "save", from: text, name }, run),
    rows: async (text, row, run) => {
      const result = await query(text, run);
      try {
        const names = result.columns.map((column) => column.name);
        const repeated = names.filter((name, i) => names.indexOf(name) !== i);
        if (repeated.length > 0) {
          throw new LakeError(
            "request",
            `rows() keys each row by column name, and ${[...new Set(repeated)].join(", ")} repeat: alias the columns apart`,
          );
        }
        const rows: z.output<typeof row>[] = [];
        // A page comes back short only at the end, and `stored` is then the whole count.
        for (let page = await result.read(0, ROWS_PAGE); ;) {
          for (const values of page.rows) {
            rows.push(
              row.parse(Object.fromEntries(names.map((name, i) => [name, values[i] ?? null]))),
            );
          }
          if (page.done && rows.length >= page.stored) return rows;
          page = await result.read(rows.length, ROWS_PAGE);
        }
      } finally {
        // A worker that has failed has nothing to release.
        result.release().catch(() => undefined);
      }
    },
    files: async () => {
      const dir = await savedFiles();
      try {
        const files: FileInfo[] = [];
        for await (const [name, handle] of dir.entries()) {
          // Chromium lists `<name>.crswap` while a write is open: not a saved file.
          if (handle.kind === "file" && FileName.safeParse(name).success) {
            files.push(infoOf(await handle.getFile(), name));
          }
        }
        const held = (await navigator.locks.query()).held ?? [];
        return {
          files: files.sort((a, b) => a.name.localeCompare(b.name)),
          changing: held.flatMap((lock) =>
            lock.name?.startsWith(OPFS.fileLock) ? [lock.name.slice(OPFS.fileLock.length)] : [],
          ),
        };
      } catch (error) {
        throw refusal(error);
      }
    },
    open: (name) =>
      onFile(name, false, async (files, checked) => (await files.getFileHandle(checked)).getFile()),
    write: (name, data) =>
      onFile(name, true, async (files, checked) => {
        const handle = await files.getFileHandle(checked, { create: true });
        // createWritable writes a swap file and replaces the file with it on close.
        await data.stream().pipeTo(await handle.createWritable());
        return infoOf(await handle.getFile(), checked);
      }),
    remove: (name) =>
      onFile(name, true, (files, checked) =>
        files.removeEntry(checked).then(
          () => true,
          (error: unknown) => {
            if (error instanceof DOMException && error.name === "NotFoundError") return false;
            throw error;
          },
        ),
      ),
  };
  return lake;
}

/**
 * A Lake for one tool call: the same Lake, but every query result it hands out is released when
 * the call ends (`end`), so a run that forgets one, or throws past it, does not leave DuckDB
 * storing rows nobody will read on the view's one connection. A result saved with `save` belongs
 * to its save, which outlives the call.
 */
export function scoped(lake: Lake): { readonly lake: Lake; readonly end: () => void } {
  const results = new Set<Result>();
  return {
    lake: {
      ...lake,
      query: async (text, run) => {
        const result = await lake.query(text, run);
        results.add(result);
        return result;
      },
    },
    end: () => {
      for (const result of results) result.release().catch(() => undefined);
      results.clear();
    },
  };
}
