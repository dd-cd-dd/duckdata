// The data worker: one per view, started by client.ts from a blob: holding this bundle. It boots
// duckdb-wasm (the blocking build, so DuckDB runs on this thread and the page never waits on it)
// with the lake attached read-only through the site, opens the view's OPFS, and hands each message
// to serve.ts, which does the work. In OPFS:
//
//   duckdata/files/<name>          saved files; SQL reads each by its name
//   duckdata/workers/<id>/         one live worker's scratch: kept results, saves in progress
//
// Several views of one conversation share the origin, so several workers (and pages, which list,
// write and delete saved files themselves) share OPFS. Each worker holds the Web Lock
// duckdata/worker/<id> for its life, and at start removes the scratch of any worker whose lock is
// gone. A save holds duckdata/file/<name> while it writes, and puts the file in place only when it
// is whole. Reads take a snapshot (a File), so nothing here holds a saved file open against
// another view. README.md, "The data layer", says why.

import {
  BROWSER_RUNTIME,
  createDuckDB,
  DuckDBDataProtocol,
  PACKAGE_VERSION,
  VoidLogger,
  type DuckDBBindings,
} from "duckdb-blocking";
import { DUCKDB_EXTENSIONS, PATHS } from "../../site";
import { Failed, type Store } from "../engine";
import { FileName, type FromWorker, OPFS, type Step } from "../protocol";
import { type Engine, noStorage, serve, type Storage } from "./serve";

/** This worker's id. Not crypto.randomUUID(), which a frame on an opaque origin does not have. */
const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
  byte.toString(16).padStart(2, "0"),
).join("");
/**
 * DuckDB's memory, and no spilling: the wasm heap tops out at 4 GiB, and with no cap DuckDB spills
 * to the worker's own memory until the browser kills the tab (measured by dd-console, whose
 * settings these are). A query too big for it fails with DuckDB's own Out of Memory Error.
 */
const MEMORY = ["SET memory_limit = '2GB'", "SET max_temp_directory_size = '0GB'"];

/** What a host's Content-Security-Policy refused this worker, for a start-up failure to name. */
const refused: string[] = [];
addEventListener("securitypolicyviolation", (event) => {
  if (event instanceof SecurityPolicyViolationEvent) {
    refused.push(`${event.blockedURI} (${event.effectiveDirective})`);
  }
});

const send = (message: FromWorker): void => {
  postMessage(message);
};

/**
 * Boot: the engine from the site (gzipped, as Pages refuses a file over 25 MiB), the extensions
 * from the site as a repository, the lake through the site's relay, then OPFS. A step that fails
 * fails the start with its own message, the step it was in, and whatever the host's policy refused.
 */
async function boot(site: string, progress: (percent: number) => void): Promise<Engine> {
  let step: Step = "engine";
  const begin = (next: Step): void => {
    step = next;
    send({ kind: "step", step });
  };
  try {
    begin("engine");
    const duckdb = `${site}${PATHS.duckdb}${PACKAGE_VERSION}/`;
    const zipped = await fetch(`${duckdb}duckdb-base.wasm.gz`);
    if (!zipped.ok || zipped.body === null) {
      throw new Error(`${zipped.url} answered ${String(zipped.status)} ${zipped.statusText}`);
    }
    const wasm = await new Response(
      zipped.body.pipeThrough(new DecompressionStream("gzip")),
    ).arrayBuffer();
    // duckdb-wasm fetches its module by URL and compiles the response. Answer that one URL with the
    // inflated bytes rather than a blob: URL, which a host's connect-src may refuse; and since
    // duckdb-wasm drops a failed compile on the floor, an unhandled rejection ends the wait.
    const module = `${duckdb}duckdb-base.wasm`;
    const network = globalThis.fetch;
    Object.defineProperty(globalThis, "fetch", {
      configurable: true,
      writable: true,
      value: (input: RequestInfo | URL, init?: RequestInit) =>
        new Request(input).url === module
          ? Promise.resolve(new Response(wasm, { headers: { "Content-Type": "application/wasm" } }))
          : network(input, init),
    });
    // DuckDB's progress estimates, which duckdb-wasm would post to the page in a form of its own.
    BROWSER_RUNTIME.progressUpdate = (_final, percent) => {
      progress(percent);
    };
    const db = await createDuckDB(
      { base: { mainModule: module, mainWorker: "" } },
      new VoidLogger(),
      BROWSER_RUNTIME,
    );
    try {
      await Promise.race([
        db.instantiate(() => undefined),
        new Promise<never>((_, reject) => {
          addEventListener("unhandledrejection", (event) => {
            reject(event.reason instanceof Error ? event.reason : new Error(String(event.reason)));
          });
        }),
      ]);
    } finally {
      Object.defineProperty(globalThis, "fetch", {
        configurable: true,
        writable: true,
        value: network,
      });
    }
    db.open({ query: { queryPollingInterval: 100 } });
    const conn = db.connect().useUnsafe((_, conn) => conn);
    const run = (sql: string): void => void db.runQuery(conn, sql);
    MEMORY.forEach(run);
    run("SET enable_progress_bar = true");

    begin("extensions");
    // DuckDB asks a repository for <repository>/<version>/<platform>/<name>.duckdb_extension.wasm.
    run(`SET custom_extension_repository = '${duckdb.slice(0, -1)}'`);
    for (const name of DUCKDB_EXTENSIONS) run(`LOAD ${name}`);
    run("SET TimeZone = 'UTC'");

    begin("lake");
    const lake = `${site}${PATHS.lake}`;
    run(
      `ATTACH 'ducklake:${lake}catalog.duckdb' AS lake ` +
        `(READ_ONLY, DATA_PATH '${lake}duckdata/', OVERRIDE_DATA_PATH true)`,
    );

    return { db, conn, storage: await openStorage(db) };
  } catch (error) {
    const said = error instanceof Error ? error.message : String(error);
    const policy =
      refused.length > 0 ? `\nThis host's sandbox policy refused ${refused.join(", ")}.` : "";
    throw new Failed("engine", `DuckDB could not start (${step}): ${said}${policy}`);
  }
}

/**
 * OPFS as the worker's Storage, with this worker's lock held and dead workers' scratch removed; or
 * memory alone, saying why, where there is no OPFS.
 */
async function openStorage(db: DuckDBBindings): Promise<Storage> {
  // A frame on an opaque origin has neither, rather than one that refuses.
  if (!("storage" in navigator) || !("locks" in navigator)) {
    return noStorage("this frame has no origin of its own to keep files under (an opaque origin)");
  }
  let files: FileSystemDirectoryHandle;
  let scratch: FileSystemDirectoryHandle;
  try {
    const home = await (
      await navigator.storage.getDirectory()
    ).getDirectoryHandle(OPFS.home, { create: true });
    files = await home.getDirectoryHandle(OPFS.files, { create: true });
    const workers = await home.getDirectoryHandle(OPFS.workers, { create: true });
    // Held until this worker dies. Taken before the sweep reads the locks, and the scratch is made
    // after, so no other worker's sweep can take this one for dead.
    await new Promise<void>((held, failed) => {
      navigator.locks
        .request(`${OPFS.workerLock}${id}`, () => {
          held();
          return new Promise<never>(() => undefined);
        })
        .catch(failed);
    });
    const live = new Set((await navigator.locks.query()).held?.map((lock) => lock.name) ?? []);
    for await (const [name] of workers.entries()) {
      if (!live.has(`${OPFS.workerLock}${name}`)) {
        await workers.removeEntry(name, { recursive: true }).catch(() => undefined);
      }
    }
    scratch = await workers.getDirectoryHandle(id, { create: true });
  } catch (error) {
    return noStorage(error instanceof Error ? `${error.name}: ${error.message}` : String(error));
  }

  /** The saved files DuckDB can read by name, as they were when registered. */
  const registered = new Map<string, { bytes: number; modified: number }>();
  let made = 0;
  return {
    keep: async (name): Promise<Store> => {
      const handle = await (
        await scratch.getFileHandle(name, { create: true })
      ).createSyncAccessHandle();
      let size = 0;
      return {
        append: (bytes) => {
          // Chromium reports a full disk as a short write, not an error (dd-console measured it).
          if (handle.write(bytes, { at: size }) !== bytes.length) {
            throw new DOMException(
              `browser storage is full after ${String(size)} bytes`,
              "QuotaExceededError",
            );
          }
          size += bytes.length;
        },
        read: (at, length) => {
          const out = new Uint8Array(length);
          handle.read(out, { at });
          return out;
        },
        close: () => {
          handle.close();
          void scratch.removeEntry(name).catch(() => undefined);
        },
      };
    },
    // Each saved file is registered as a File (a snapshot read through FileReaderSync, which takes
    // no lock), so `from 'name.parquet'` reads it. Files another view saved since the last query
    // are picked up, replaced ones registered again, deleted ones dropped. A name that is not a
    // saved file's (Chromium's `<name>.crswap` while a page writes) is passed over.
    register: async () => {
      const seen = new Set<string>();
      for await (const [name, handle] of files.entries()) {
        if (handle.kind !== "file" || !FileName.safeParse(name).success) continue;
        const file = await handle.getFile();
        seen.add(name);
        const was = registered.get(name);
        if (was?.bytes === file.size && was.modified === file.lastModified) continue;
        if (was) db.dropFile(name);
        db.registerFileHandle(name, file, DuckDBDataProtocol.BROWSER_FILEREADER, true);
        registered.set(name, { bytes: file.size, modified: file.lastModified });
      }
      for (const name of registered.keys()) {
        if (!seen.has(name)) {
          db.dropFile(name);
          registered.delete(name);
        }
      }
    },
    // DuckDB writes into a scratch file through a sync handle registered under the scratch name;
    // dropping the name flushes and closes it, and the whole file is then moved over the old one.
    save: (name, signal, write) =>
      navigator.locks.request(`${OPFS.fileLock}${name}`, { signal }, async () => {
        const partial = `save-${String(++made)}-${name}`;
        const handle = await scratch.getFileHandle(partial, { create: true });
        db.registerFileHandle(
          partial,
          await handle.createSyncAccessHandle(),
          DuckDBDataProtocol.BROWSER_FSACCESS,
          true,
        );
        const wrote = await write(partial).catch(async (error: unknown) => {
          db.dropFile(partial);
          await scratch.removeEntry(partial).catch(() => undefined);
          throw error;
        });
        db.dropFile(partial);
        if (handle.move) {
          await handle.move(files, name);
        } else {
          const target = await (await files.getFileHandle(name, { create: true })).createWritable();
          await (await handle.getFile()).stream().pipeTo(target);
          await scratch.removeEntry(partial);
        }
        const file = await (await files.getFileHandle(name)).getFile();
        return { file: { name, bytes: file.size, modified: file.lastModified }, made: wrote };
      }),
  };
}

const answer = serve(boot, send);
addEventListener("message", (event) => {
  answer(event.data);
});
