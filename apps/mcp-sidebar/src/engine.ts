// The page's side of the engine: one worker (engine.worker.ts), started as the sidebar loads so
// DuckDB is warm by the first call, and `query`, which every tool runs SQL through. A query whose
// signal fires is stopped the only way a blocking engine can be: its worker is terminated (with
// every query queued behind it) and a fresh one started. Other views of the conversation query it
// too, over a BroadcastChannel.

import { Asked, CHANNEL, type Reply, type Request, type Result } from "./protocol";
import EngineWorker from "./engine.worker.ts?worker&inline";

let worker: Worker;
let ids = 0;
const waiting = new Map<number, (reply: Reply) => void>();
const message = (error: unknown): string =>
  error instanceof Error ? error.message : String(error);

/**
 * DuckDB's error, but for a missing table the lake's shape in place of DuckDB's guess, which names
 * tables as lake.<dataset>.<table> and is rarely the one meant (lake.data.bls.ces, a dataset, gets
 * "Did you mean lake.hmda.census_tracts?"); and the show_tables call for a lake path it underlines.
 */
function explained(error: string): string {
  if (!error.startsWith("Catalog Error: Table with name ")) return error;
  const [first = "", ...rest] = error
    .split("\n")
    .filter((line) => !line.startsWith("Did you mean"));
  const at = rest.findIndex((line) => line.startsWith("LINE "));
  const carets = rest[at + 1] ?? "";
  const path = (rest[at] ?? "").slice(carets.indexOf("^"), carets.lastIndexOf("^") + 1);
  return [
    first,
    "A lake table is lake.<layer>.<source>.<dataset>.<table>; find it with show_tables.",
    ...rest,
    ...(at >= 0 && /^lake\.[^\s,()]+$/i.test(path) && !path.endsWith("...")
      ? [`Next: show_tables ${JSON.stringify({ schemas: [path] })}`]
      : []),
  ].join("\n");
}

function start(): void {
  worker = new EngineWorker();
  worker.addEventListener("message", ({ data }: MessageEvent<Reply>) => {
    waiting.get(data.id)?.(data);
    waiting.delete(data.id);
  });
}

/**
 * The first `limit` rows of `sql` (1,000 if unsaid), with `truncated` saying whether there were
 * more. Rejects with DuckDB's own message, or with the signal's reason once it fires.
 */
export function query(
  sql: string,
  { limit, signal }: { limit?: number; signal?: AbortSignal } = {},
): Promise<Result> {
  signal?.throwIfAborted();
  const id = ++ids;
  const request: Request = limit === undefined ? { id, sql } : { id, sql, limit };
  return new Promise<Result>((resolve, reject) => {
    const stop = (): void => {
      const error = `stopped: ${message(signal?.reason)}`;
      for (const [other, answer] of waiting) answer({ id: other, ok: false, error });
      waiting.clear();
      worker.terminate();
      start();
    };
    signal?.addEventListener("abort", stop, { once: true });
    waiting.set(id, (reply) => {
      signal?.removeEventListener("abort", stop);
      if (reply.ok)
        resolve({ columns: reply.columns, rows: reply.rows, truncated: reply.truncated });
      else reject(new Error(explained(reply.error)));
    });
    worker.postMessage(request);
  });
}

start();

/** DuckDB's version once the first engine has booted (the shell shows it), or why it did not. */
export const booted: Promise<string> = query("select version()").then(({ rows }) => {
  const version = rows[0]?.[0];
  return typeof version === "string" ? version : "";
});

const channel = new BroadcastChannel(CHANNEL);
/** A view asks again every few seconds until answered: a query already taken is run once. */
const taken = new Set<number>();
channel.addEventListener("message", ({ data }: MessageEvent<unknown>) => {
  const asked = Asked.safeParse(data);
  if (!asked.success || taken.has(asked.data.id)) return;
  const { id, sql, limit } = asked.data;
  taken.add(id);
  void query(sql, limit === undefined ? {} : { limit }).then(
    ({ columns, rows, truncated }) => {
      channel.postMessage({ id, ok: true, columns, rows, truncated } satisfies Reply);
    },
    (error: unknown) => {
      channel.postMessage({ id, ok: false, error: message(error) } satisfies Reply);
    },
  );
});
