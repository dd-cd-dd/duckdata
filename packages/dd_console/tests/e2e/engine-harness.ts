// A test-only page that drives the query worker with no UI, for tests/e2e/engine.spec.ts.
//
//   /tests/e2e/engine-harness.html?lake=<url>&sql=<text>&sql=<text>…&cancelFirstAfterMs=<n>
//
// It boots the worker against `lake` (default: this origin), runs each `sql` in order with the
// cache on, and cancels the first run after `cancelFirstAfterMs` if given. Each outcome is one
// line in #result, read straight from the manifest and .arrows file in OPFS, as the UI will.
// <body data-done="yes"> marks the end.

import { tableFromIPC, type TypeMap } from "apache-arrow";
import * as v from "valibot";
import {
  arrowsFileName,
  type FromWorker,
  FromWorkerSchema,
  manifestFileName,
  QUERIES_PATH,
  RunManifestSchema,
  STALE_MS,
  type ToWorker,
  UI_POLL_MS,
} from "../../src/shared/protocol";

const params = new URL(location.href).searchParams;
const lakeUrl = params.get("lake") ?? new URL("/", location.href).href;
const sqls = params.getAll("sql");
const cancelFirstAfterMs = Number(params.get("cancelFirstAfterMs") ?? "-1");

const element = (id: string): HTMLElement => {
  const found = document.getElementById(id);
  if (found === null) {
    throw new Error(`#${id} missing`);
  }
  return found;
};
const result = element("result");
const log = element("log");
const out = (line: string): void => {
  result.textContent += `${line}\n`;
};

const worker = new Worker(new URL("../../src/worker/engine.ts", import.meta.url), {
  type: "module",
});
const send = (msg: ToWorker): void => {
  worker.postMessage(msg);
};
const waiting: { wanted: (m: FromWorker) => boolean; resolve: (m: FromWorker) => void }[] = [];
const seen: FromWorker[] = [];
const next = (wanted: (m: FromWorker) => boolean): Promise<FromWorker> =>
  new Promise((resolve) => {
    const earlier = seen.findIndex(wanted);
    if (earlier >= 0) {
      const [m] = seen.splice(earlier, 1);
      if (m !== undefined) {
        resolve(m);
        return;
      }
    }
    waiting.push({ wanted, resolve });
  });
worker.onmessage = (e: MessageEvent<unknown>) => {
  const parsed = v.safeParse(FromWorkerSchema, e.data);
  if (!parsed.success) {
    out(`invalid message from engine: ${v.summarize(parsed.issues)}`);
    return;
  }
  const m = parsed.output;
  log.textContent += `${JSON.stringify(m.type === "ready" ? { ...m, catalog: "…", keywords: "…", quoteWords: "…" } : m)}\n`;
  const index = waiting.findIndex((w) => w.wanted(m));
  const waiter = waiting[index];
  if (waiter === undefined) {
    seen.push(m);
  } else {
    waiting.splice(index, 1);
    waiter.resolve(m);
  }
};
worker.onerror = (e) => {
  out(`worker error: ${e.message}`);
};

async function runDir(key: string): Promise<FileSystemDirectoryHandle> {
  let dir = await navigator.storage.getDirectory();
  for (const name of [...QUERIES_PATH, key]) {
    dir = await dir.getDirectoryHandle(name);
  }
  return dir;
}

/** Poll the manifest until it is terminal, then describe it (and the stored table) in one line. */
async function outcome(key: string, runId: string, source: string): Promise<string> {
  const dir = await runDir(key);
  const tick = (): Promise<void> => new Promise((resolve) => setTimeout(resolve, UI_POLL_MS));
  let busySince = Number.POSITIVE_INFINITY;
  for (;;) {
    // The worker replaces the manifest atomically on every write. A File read across a replace
    // fails with NotReadableError or NotFoundError, so both mean "read it again next tick", and
    // only a failure that lasts STALE_MS is real.
    const text = await dir
      .getFileHandle(manifestFileName(runId))
      .then((handle) => handle.getFile())
      .then((file) => file.text())
      .catch((e: unknown) => {
        if (
          e instanceof DOMException &&
          (e.name === "NotReadableError" || e.name === "NotFoundError") &&
          performance.now() - Math.min(busySince, performance.now()) < STALE_MS
        ) {
          return "busy" as const;
        }
        throw e;
      });
    if (text === "busy") {
      busySince = Math.min(busySince, performance.now());
      await tick();
      continue;
    }
    busySince = Number.POSITIVE_INFINITY;
    const raw: unknown = JSON.parse(text);
    const m = v.parse(RunManifestSchema, raw);
    switch (m.state) {
      case "running":
        await tick();
        continue;
      case "failed":
        return `${source} failed ${m.phase} ${m.error.kind}: ${m.error.kind === "removed" ? "" : m.error.message}`;
      case "cancelled":
        return `${source} cancelled ${m.phase}`;
      case "done": {
        const file = await (await dir.getFileHandle(arrowsFileName(runId))).getFile();
        const table = tableFromIPC<TypeMap>(new Uint8Array(await file.arrayBuffer()));
        const first: unknown = table.getChildAt(0)?.get(0);
        return [
          `${source} done rows=${String(table.numRows)} stored=${String(m.rowsStored)}`,
          `bytes=${String(file.size)}/${String(m.bytesStored)}`,
          `cacheability=${
            m.cacheability.kind === "uncacheable-select"
              ? `uncacheable-select(volatile=${m.cacheability.volatile.join(",")};outside=${m.cacheability.outsideLake.join(",")})`
              : m.cacheability.kind
          } first=${String(first)}`,
        ].join(" ");
      }
    }
  }
}

async function main(): Promise<void> {
  send({ type: "start", lakeUrl });
  const ready = await next((m) => m.type === "ready" || m.type === "engine-failed");
  if (ready.type !== "ready") {
    out(`boot: ${JSON.stringify(ready)}`);
    return;
  }
  out(
    `ready snapshot=${ready.lake.snapshotId} republishCheck=${ready.lake.catalogFingerprint.kind} schemas=${ready.catalog.map((n) => n.name).join(",")} cache=${String(ready.cache.reusableRuns)}`,
  );
  for (const [index, sql] of sqls.entries()) {
    const runId = crypto.randomUUID();
    send({ type: "submit", runId, sql, cache: "use" });
    const reply = await next(
      (m) =>
        (m.type === "accepted" || m.type === "rejected" || m.type === "run-failed") &&
        m.requestedRunId === runId,
    );
    if (reply.type === "accepted") {
      if (index === 0 && cancelFirstAfterMs >= 0) {
        setTimeout(() => {
          send({ type: "cancel", runId });
        }, cancelFirstAfterMs);
      }
      out(await outcome(reply.key, reply.manifestRunId, reply.source));
      if (reply.source === "fresh") {
        // Every fresh run ends with a cache message; after it, the worker is idle again.
        await next((m) => m.type === "cache");
      }
    } else if (reply.type === "rejected") {
      out(`rejected ${reply.reason}`);
    } else {
      out(`other ${JSON.stringify(reply)}`);
    }
  }
  const causes = seen.flatMap((m) =>
    m.type !== "cache-off"
      ? []
      : [
          m.cause.kind === "statement"
            ? ` "${m.cause.firstLine}"`
            : ` one-of-${String(m.cause.statements)}`,
        ],
  );
  out(`end cache-off=${String(causes.length)}${causes.join("")}`);
}

main()
  .catch((e: unknown) => {
    out(`harness error: ${String(e)}`);
  })
  .finally(() => {
    document.body.dataset["done"] = "yes";
  });
