// What a test needs to run a tool's `run` in Node as the view runs it, with no browser: a Lake
// whose worker is the real request handling on the Node build of the same duckdb-wasm (no lake
// attached), and a ToolContext of it. Not a test file itself (vitest runs only *.test.ts).
//
//   const context = await toolContext();
//   const outcome = await tool.call({ sql: "select 1" }, context);

import { mkdtemp, readdir, rename, stat } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  createDuckDB,
  DuckDBDataProtocol,
  NODE_RUNTIME,
  VoidLogger,
} from "@duckdb/duckdb-wasm/blocking";
import { vi } from "vite-plus/test";
import { z } from "zod";
import { NEXT } from "../answer";
import { type Lake, openLake } from "../data/client";
import { memoryStore } from "../data/engine";
import { FileName } from "../data/protocol";
import { type Boot, serve, type Storage } from "../data/worker/serve";
import { ENGINE_WASM } from "../files";
import { ToolDefinitionShape } from "../tool";
import type { ToolContext } from "../view/tool";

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
 * Boot the Node engine as the worker boots the browser's: UTC and DuckDB's progress estimates on,
 * saved files in a new temporary directory, as OPFS holds them in a browser: a save is written
 * beside them and moved in whole, and each file is registered with DuckDB under its name before a
 * query reads. There are no locks (one test, one thread).
 */
const nodeBoot: Boot = async (_site, progress) => {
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
  void db.runQuery(conn, "SET enable_progress_bar = true");
  void db.runQuery(conn, "SET TimeZone = 'UTC'");
  const files = await mkdtemp(join(tmpdir(), "dd-mcp-files-"));
  const scratch = await mkdtemp(join(tmpdir(), "dd-mcp-scratch-"));
  const registered = new Set<string>();
  let made = 0;
  const storage: Storage = {
    keep: () => Promise.resolve(memoryStore()),
    register: async () => {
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
  return { db, conn, storage };
};

/** A Worker whose other side is serve(), each message cloned on the way as postMessage does. */
class NodeWorker extends EventTarget {
  private readonly answer = serve(nodeBoot, (message) => {
    const data = structuredClone(message);
    setTimeout(() => this.dispatchEvent(new MessageEvent("message", { data })));
  });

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

/**
 * A ToolContext as the view gives a run, with no host: a Lake of its own, as `openLake` makes one
 * in the view, whose worker is serve() in this thread on the Node engine; a signal that never
 * fires; and progress recorded in `percents`. `site` names where the view would be served, which
 * nothing here fetches.
 */
export async function toolContext(): Promise<ToolContext & { readonly percents: number[] }> {
  vi.stubGlobal("Worker", NodeWorker);
  vi.stubGlobal("document", new EventTarget());
  // The client starts a worker of its own origin by URL; here every module is a file: URL.
  vi.stubGlobal("location", { origin: new URL(import.meta.url).origin });
  const site = new URL("https://dd-mcp.test/");
  const lake: Lake = openLake(site);
  const percents: number[] = [];
  return Promise.resolve({
    site,
    lake,
    signal: new AbortController().signal,
    progress: (percent) => percents.push(percent),
    host: undefined,
    percents,
  });
}
