// What a test needs to run a tool's `run` in Node as the view runs it, with no browser: the site
// served (the real function, the knowledge base and DuckDB's files), a Lake whose worker is the
// real request handling on the Node build of the same duckdb-wasm, with the published lake
// attached, and a ToolContext of both. Not a test file itself (vitest runs only *.test.ts).
//
//   const context = await toolContext();                 // the lake attached, the site served
//   const outcome = await tool.call({ schemas: ["data"] }, context);

import { copyFile, mkdir, mkdtemp, readdir, rename, stat, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  createDuckDB,
  DuckDBDataProtocol,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { vi } from "vite-plus/test";
import { type Lake, openLake } from "../data/client";
import { type Engine, type Boot, serve, type Storage } from "../data/worker/serve";
import { memoryStore } from "../data/engine";
import { FileName } from "../data/protocol";
import { ENGINE_WASM, extensionRepository, siteFiles } from "../files";
import { createHandler } from "../server/mcp";
import { DUCKDB_EXTENSIONS, LAKE_ORIGIN } from "../site";
import { z } from "zod";
import { NEXT } from "../answer";
import { ToolDefinitionShape } from "../tool";
import type { ToolContext } from "../view/tool";

let served: Promise<URL> | undefined;

/**
 * Every `Next:` pointer of an answer, each checked as the agent would send it: it is a line of its
 * own (`NEXT`), it names a tool, and that tool's own input takes its arguments, defaults and all.
 * A tool's tests pass every answer through this, so a pointer that would be refused fails them.
 */
export function nextCalls(
  text: string,
): { readonly tool: string; readonly args: Readonly<Record<string, unknown>> }[] {
  const definitions = Object.values(
    import.meta.glob("../tools/*/tool.ts", { eager: true, import: "default" }),
  ).map((tool) => ToolDefinitionShape.parse(tool));
  const lines = text.split("\n").filter((line) => line.startsWith("Next: "));
  const calls = [...text.matchAll(NEXT)].map(([line, tool = "", json = ""]) => {
    const definition = definitions.find(({ name }) => name === tool);
    if (definition === undefined) throw new Error(`${line}: no tool is named ${tool}`);
    const args = z.record(z.string(), z.unknown()).parse(JSON.parse(json));
    const checked = definition.input.safeParse(args);
    if (!checked.success) throw new Error(`${line}: ${z.prettifyError(checked.error)}`);
    return { tool, args };
  });
  if (calls.length !== lines.length) {
    throw new Error(`a Next: is not a line of its own:\n${lines.join("\n")}`);
  }
  return calls;
}

/**
 * The site, served from this process on a free port of 127.0.0.1 for the rest of the test file:
 * the real function (src/server/mcp.ts) in front of the files a build serves (src/files.ts), so
 * `kb/`, `duckdb/` and `/mcp` answer as they would deployed, and `lake/` is relayed. Only for
 * readers that wait asynchronously (fetch, netgrep, the MCP client). nodeLake does not read it:
 * DuckDB's Node build reads only local files (its extensions and a copy of the catalog).
 */
export function servedSite(): Promise<URL> {
  served ??= (async () => {
    const files = await siteFiles();
    const definitions = import.meta.glob("../tools/*/tool.ts", { eager: true, import: "default" });
    const server = createServer();
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    const address = server.address();
    if (address === null || typeof address === "string") throw new Error("no port");
    const site = `http://127.0.0.1:${String(address.port)}/`;
    const handler = createHandler({
      tools: Object.values(definitions).map((tool) => ToolDefinitionShape.parse(tool)),
      html: "<!doctype html><title>view</title>",
      site,
    });
    const assets = {
      fetch: async (request: Request): Promise<Response> => {
        const read = files.get(decodeURIComponent(new URL(request.url).pathname.slice(1)));
        if (read === undefined) return new Response("not found", { status: 404 });
        const type = request.url.endsWith(".md") ? "text/markdown; charset=utf-8" : "";
        return new Response(new Uint8Array(await read()), {
          headers: {
            "Access-Control-Allow-Origin": "*",
            ...(type ? { "Content-Type": type } : {}),
          },
        });
      },
    };
    server.on("request", (incoming, outgoing) => {
      void (async () => {
        const chunks: Buffer[] = [];
        for await (const chunk of incoming) if (chunk instanceof Buffer) chunks.push(chunk);
        const headers = new Headers();
        for (const [name, value] of Object.entries(incoming.headers)) {
          if (typeof value === "string") headers.set(name, value);
        }
        const method = incoming.method ?? "GET";
        const response = await handler.fetch(
          new Request(new URL(incoming.url ?? "/", site), {
            method,
            headers,
            ...(method === "GET" || method === "HEAD" ? {} : { body: Buffer.concat(chunks) }),
          }),
          { ASSETS: assets },
        );
        outgoing.writeHead(response.status, Object.fromEntries(response.headers));
        outgoing.end(Buffer.from(await response.arrayBuffer()));
      })().catch((error: unknown) => {
        outgoing.writeHead(500).end(String(error));
      });
    });
    server.unref();
    return new URL(site);
  })();
  return served;
}

/** Where the lake's catalog is kept between runs, by its ETag, so a run downloads it only when it changed. */
const CATALOG_CACHE = join(import.meta.dirname, "../../node_modules/.cache/dd-mcp/lake");

/**
 * A copy of the published lake's catalog in a file of its own. duckdb-wasm's Node build cannot
 * attach the catalog read-only, whether over HTTPS or from a local file ("database does not
 * exist", measured), but attaches a writable copy, which the next boot does not see.
 */
async function catalogCopy(): Promise<string> {
  const url = `${LAKE_ORIGIN}/catalog.duckdb`;
  const head = await fetch(url, { method: "HEAD" });
  const tag = (head.headers.get("etag") ?? "").replaceAll(/\W/g, "");
  const cached = join(CATALOG_CACHE, `${tag || "untagged"}.duckdb`);
  if (!tag || !(await stat(cached).catch(() => undefined))) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url} answered ${String(response.status)}`);
    await mkdir(CATALOG_CACHE, { recursive: true });
    await writeFile(`${cached}.partial`, Buffer.from(await response.arrayBuffer()));
    await rename(`${cached}.partial`, cached);
  }
  const copy = join(await mkdtemp(join(tmpdir(), "dd-mcp-catalog-")), "catalog.duckdb");
  await copyFile(cached, copy);
  return copy;
}

/**
 * Saved files in a directory, as OPFS holds them in a browser: a save is written beside them and
 * moved in whole, and each file is registered with DuckDB under its name before a query reads.
 * There are no locks (one test, one thread). Several Lakes given the same directory share their
 * files, as a conversation's views do.
 */
async function dirStorage(engine: Pick<Engine, "db">, files: string): Promise<Storage> {
  const { db } = engine;
  const scratch = await mkdtemp(join(tmpdir(), "dd-mcp-scratch-"));
  const registered = new Set<string>();
  let made = 0;
  return {
    keep: () => Promise.resolve(memoryStore()),
    refresh: async () => {
      const names = new Set(
        (await readdir(files)).filter((name) => FileName.safeParse(name).success),
      );
      for (const name of names) {
        if (!registered.has(name)) {
          db.registerFileURL(name, join(files, name), DuckDBDataProtocol.NODE_FS, false);
          registered.add(name);
        }
      }
      for (const name of registered) {
        if (!names.has(name)) {
          db.dropFile(name);
          registered.delete(name);
        }
      }
    },
    save: async (name, signal, write) => {
      signal.throwIfAborted();
      const partial = join(scratch, `save-${String(++made)}-${name}`);
      const wrote = await write(partial);
      await rename(partial, join(files, name));
      const { size, mtimeMs } = await stat(join(files, name));
      return { file: { name, bytes: size, modified: Math.trunc(mtimeMs) }, made: wrote };
    },
  };
}

/** The extension repository, checked once per test file. */
let repository: Promise<string> | undefined;

/**
 * Boot the Node engine as the worker boots the browser's: UTC, DuckDB's progress estimates on,
 * then, if `lake`, the extensions (the same pinned files the site serves, read from disk) and the
 * published lake attached as `lake`. Only what DuckLake answers from the catalog works: the Node
 * runtime answers every HTTP read, the lake's data files included, as a 404 (README.md).
 * Saved files live in `files` (a new temporary directory unless given).
 */
export const nodeBoot =
  ({ lake = true, files }: { readonly lake?: boolean; readonly files?: string } = {}): Boot =>
  async (_site, progress) => {
    NODE_RUNTIME.progressUpdate = (_final, percent) => {
      progress(percent);
    };
    const db = await createDuckDB(
      { base: { mainModule: ENGINE_WASM, mainWorker: "" } },
      new VoidLogger(),
      NODE_RUNTIME,
    );
    await db.instantiate(() => undefined);
    db.open({ query: { queryPollingInterval: 100 } });
    const conn = db.connect().useUnsafe((_, id) => id);
    const run = (sql: string): void => void db.runQuery(conn, sql);
    run("SET enable_progress_bar = true");
    run("SET TimeZone = 'UTC'");
    if (lake) {
      repository ??= extensionRepository();
      run(`SET custom_extension_repository = '${await repository}'`);
      for (const name of DUCKDB_EXTENSIONS) run(`LOAD ${name}`);
      db.registerFileURL("catalog.duckdb", await catalogCopy(), DuckDBDataProtocol.NODE_FS, true);
      run(
        `ATTACH 'ducklake:catalog.duckdb' AS lake (DATA_PATH '${LAKE_ORIGIN}/duckdata/', OVERRIDE_DATA_PATH true)`,
      );
    }
    const dir = files ?? (await mkdtemp(join(tmpdir(), "dd-mcp-files-")));
    return { db, conn, storage: await dirStorage({ db }, dir) };
  };

/** Every stand-in Worker made, newest last, for a test that makes one fail. */
export const workers: NodeWorker[] = [];
/** Each Lake's boot, by the site its worker is started for. */
const boots = new Map<string, Boot>();

/** A Worker whose other side is serve(), each message cloned on the way as postMessage does. */
class NodeWorker extends EventTarget {
  constructor() {
    super();
    workers.push(this);
  }

  private readonly answer = serve(
    (site, progress) => {
      const boot = boots.get(site);
      if (boot === undefined) throw new Error(`no boot for ${site}`);
      return boot(site, progress);
    },
    (message) => {
      const data = structuredClone(message);
      setTimeout(() => this.dispatchEvent(new MessageEvent("message", { data })));
    },
  );

  postMessage(message: unknown): void {
    const data = structuredClone(message);
    setTimeout(() => {
      this.answer(data);
    });
  }

  terminate(): void {
    // Nothing runs off this thread.
  }
}

let lakes = 0;

/**
 * A Lake of its own, as `openLake` makes one in the view, whose worker is serve() in this thread
 * booted by `boot` (by default the Node engine with the published lake attached). The page's own
 * file calls (files, open, write, remove) need OPFS and fail `storage` in Node; SQL saves and
 * reads saved files by name as in a browser.
 */
export function nodeLake(boot: Boot = nodeBoot()): Lake {
  vi.stubGlobal("Worker", NodeWorker);
  vi.stubGlobal("document", new EventTarget());
  // The client starts a worker of its own origin by URL; here every module is a file: URL.
  vi.stubGlobal("location", { origin: new URL(import.meta.url).origin });
  const site = `https://lake-${String(++lakes)}.test/`;
  boots.set(site, boot);
  return openLake(new URL(site));
}

/**
 * A ToolContext as the view gives a run: the served site, a nodeLake (the published lake
 * attached unless `lake` is false), a signal that fires only if the test aborts `stop`, and
 * progress recorded in `percents`. No host.
 */
export async function toolContext({
  lake = true,
  stop = new AbortController(),
}: { readonly lake?: boolean; readonly stop?: AbortController } = {}): Promise<
  ToolContext & { readonly percents: number[] }
> {
  const percents: number[] = [];
  return {
    site: await servedSite(),
    lake: nodeLake(nodeBoot({ lake })),
    signal: stop.signal,
    progress: (percent) => percents.push(percent),
    host: undefined,
    percents,
  };
}
