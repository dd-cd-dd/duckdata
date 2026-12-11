<script lang="ts">
  // The console: owns the query worker, the engine and run views, the OPFS polling loop and the
  // layout. Run state lives in OPFS, written only by the worker; this side polls it every
  // UI_POLL_MS and turns every state into explicit text through status.ts.

  import { untrack } from "svelte";
  import * as v from "valibot";
  import {
    type CacheMode,
    type CatalogNode,
    chooseLakeUrl,
    type DoneManifest,
    type FromWorker,
    FromWorkerSchema,
    PAGE_ROWS,
    type RunError,
    type ToWorker,
    UI_POLL_MS,
    STALE_MS,
  } from "./shared/protocol";
  import {
    type ActiveRunView,
    type CacheView,
    cacheLine,
    clearCacheGate,
    clearedNote,
    type EngineAction,
    type EngineView,
    engineLine,
    isActive,
    pageCount,
    type PageView,
    type RunAction,
    type RunView,
    runGate,
    runLine,
  } from "./status";
  import { readManifest, readPage } from "./store";
  import Editor from "./Editor.svelte";
  import Tree from "./Tree.svelte";
  import Results from "./Results.svelte";
  import type { Completion, EditorApi } from "./editor";

  /**
   * ?lake=<http(s) URL ending in /> overrides the lake this build reads: VITE_LAKE_URL when the
   * build was given one (production: the lake is on another origin), else the directory this page
   * is served from (dev and the tests: Vite serves the lake beside the page).
   */
  const lakeUrl: string = chooseLakeUrl(location.href, import.meta.env.VITE_LAKE_URL ?? "");
  const modKey = /Mac|iPhone|iPad/.test(navigator.userAgent) ? "⌘" : "Ctrl";

  let engineView = $state.raw<EngineView>({
    s: "starting-worker",
    lakeUrl,
    since: Date.now(),
  });
  let runView = $state.raw<RunView>({ s: "idle" });
  let cacheView = $state.raw<CacheView>({ kind: "unknown" });
  /** The tree and completion data from the latest ready; kept while the lake is marked changed. */
  let catalog = $state.raw<
    | { kind: "none" }
    | { kind: "loaded"; nodes: CatalogNode[]; keywords: string[]; quoteWords: string[] }
  >({ kind: "none" });
  /** The editor's text, kept current by its onChange. */
  let sql = $state("");
  let editor: { kind: "none" } | { kind: "ready"; api: EditorApi } = { kind: "none" };
  /** The UI clock (epoch ms); ticks every 250 ms while anything shows a timer or an age. */
  let now = $state(Date.now());

  const completion = $derived<Completion>(
    catalog.kind === "loaded"
      ? { kind: "lake", nodes: catalog.nodes, keywords: catalog.keywords }
      : { kind: "none" },
  );
  const engineStatus = $derived(engineLine(engineView, now));
  const runStatus = $derived(runLine(runView, cacheView, now));
  const runOpen = $derived(runGate(engineView, runView, cacheView));
  const clearOpen = $derived(clearCacheGate(engineView, runView, cacheView));
  const ticking = $derived(
    engineView.s === "starting-worker" ||
      engineView.s === "loading" ||
      isActive(runView) ||
      (runView.s === "done" && runView.page.s === "loading") ||
      // A CACHED line says how long ago the result was stored.
      (runView.s === "done" && runView.source === "cache") ||
      cacheView.kind === "clearing",
  );

  $effect(() => {
    if (!ticking) {
      return;
    }
    now = Date.now();
    const timer = setInterval(() => {
      now = Date.now();
    }, 250);
    return () => {
      clearInterval(timer);
    };
  });

  // -------------------------------------------------------------------------------------------
  // The worker
  // -------------------------------------------------------------------------------------------

  let worker: { kind: "none" } | { kind: "live"; worker: Worker } = { kind: "none" };

  function send(msg: ToWorker): void {
    if (worker.kind === "live") {
      worker.worker.postMessage(msg);
    }
  }

  /**
   * Terminate the current worker, if any, and boot a new one. The new worker's startup sweep
   * deletes every uncached result of the worker it replaces, so a shown result that was not cached
   * is discarded now, in words, rather than left on screen to fail at the next page.
   */
  function startEngine(): void {
    if (worker.kind === "live") {
      worker.worker.terminate();
    }
    if (runView.s === "done" && runView.m.cacheability.kind !== "cacheable") {
      runView = {
        s: "discarded",
        runId: runView.runId,
        why: "engine-restarted",
        rows: runView.m.rowsStored,
      };
    }
    const w = new Worker(new URL("./worker/engine.ts", import.meta.url), { type: "module" });
    worker = { kind: "live", worker: w };
    const current = (): boolean => worker.kind === "live" && worker.worker === w;
    engineView = { s: "starting-worker", lakeUrl, since: Date.now() };
    w.onmessage = (e: MessageEvent<unknown>) => {
      if (current()) {
        onMessage(e.data);
      }
    };
    w.onerror = (e: ErrorEvent) => {
      e.preventDefault();
      if (current()) {
        crashed(e.message === "" ? "the worker failed to load or threw" : e.message);
      }
    };
    w.onmessageerror = () => {
      if (current()) {
        crashed("a message from the engine could not be read");
      }
    };
    send({ type: "start", lakeUrl });
  }

  $effect(() => {
    // Untracked: startEngine reads runView, and this effect must run once, not on every change.
    untrack(startEngine);
    return () => {
      if (worker.kind === "live") {
        worker.worker.terminate();
        worker = { kind: "none" };
      }
    };
  });

  function crashed(error: string): void {
    engineView = { s: "failed", at: "worker", error };
    if (isActive(runView)) {
      failRun(runView.runId, internal(`engine crashed during the run: ${error}`));
    }
  }

  /**
   * Retry, Reattach, Restart and Force stop. A run still in flight cannot finish on the old worker:
   * the user's restart cancelled it, which is said as such, never as a failure.
   */
  function restartEngine(): void {
    if (isActive(runView)) {
      runView = { s: "cancelled", runId: runView.runId, how: "engine-restarted" };
    }
    startEngine();
  }

  function onMessage(data: unknown): void {
    const parsed = v.safeParse(FromWorkerSchema, data);
    if (!parsed.success) {
      crashed(`invalid message from engine: ${v.summarize(parsed.issues)}`);
      return;
    }
    const msg: FromWorker = parsed.output;
    switch (msg.type) {
      case "engine":
        engineView = {
          s: "loading",
          lakeUrl,
          stage: msg.stage,
          since: msg.at,
          progress: { kind: "none" },
        };
        return;
      case "engine-progress":
        if (engineView.s === "loading") {
          engineView = { ...engineView, progress: { kind: "unpacked", bytes: msg.unpackedBytes } };
        }
        return;
      case "ready":
        engineView = {
          s: "ready",
          lake: msg.lake,
          bootMs: msg.bootMs,
          cache: { kind: "on" },
        };
        catalog = {
          kind: "loaded",
          nodes: msg.catalog,
          keywords: msg.keywords,
          quoteWords: msg.quoteWords,
        };
        cacheView = { kind: "known", stats: msg.cache, cleared: { kind: "no" } };
        // A rejection ("reattach first", "engine not ready") described the engine this one
        // replaced; nothing ran, so there is nothing else to show.
        if (runView.s === "rejected") {
          runView = { s: "idle" };
        }
        return;
      case "engine-failed":
        engineView = { s: "failed", at: msg.at, error: msg.error };
        // A run that was never accepted has no manifest to report its end; one that was is
        // finished by the worker's terminal manifest, which the poll still picks up.
        if (runView.s === "submitted") {
          failRun(runView.runId, internal(`engine failed before the run started: ${msg.error}`));
        }
        return;
      case "lake-changed":
        if (engineView.s === "ready") {
          engineView = { s: "lake-changed", lake: engineView.lake };
        }
        return;
      case "cache-off":
        if (engineView.s === "ready") {
          engineView = { ...engineView, cache: { kind: "off", cause: msg.cause } };
        }
        return;
      case "accepted":
        if (runView.s === "submitted" && runView.runId === msg.requestedRunId) {
          poll(msg.requestedRunId, msg.key, msg.manifestRunId, msg.source);
        }
        return;
      case "rejected":
        if (isActive(runView) && runView.runId === msg.requestedRunId) {
          runView = { s: "rejected", runId: msg.requestedRunId, reason: msg.reason };
        }
        return;
      case "run-failed":
        failRun(msg.requestedRunId, msg.error);
        return;
      case "cache":
        cacheView = { kind: "known", stats: msg.stats, cleared: msg.cleared };
        // Clear cache removes every result this tab can show: all cached results, and this
        // worker's own last run.
        if (msg.cleared.kind === "yes" && runView.s === "done") {
          runView = {
            s: "discarded",
            runId: runView.runId,
            why: "cache-cleared",
            rows: runView.m.rowsStored,
          };
        }
        return;
    }
  }

  // -------------------------------------------------------------------------------------------
  // Runs
  // -------------------------------------------------------------------------------------------

  const internal = (message: string): RunError => ({ kind: "internal", message });
  type LoadingPage = Extract<PageView, { s: "loading" }>;

  /** The current run, if it is this run and still waiting on the engine. */
  function activeRun(runId: string): { kind: "none" } | { kind: "run"; run: ActiveRunView } {
    return isActive(runView) && runView.runId === runId
      ? { kind: "run", run: runView }
      : { kind: "none" };
  }

  function failRun(runId: string, error: RunError): void {
    if (activeRun(runId).kind === "run") {
      runView = { s: "failed", runId, from: "ui", error };
    }
  }

  /** Submit `text`: the editor's, or for [Run fresh] the SQL of the result it sits next to. */
  function run(text: string, cache: CacheMode): void {
    if (runOpen.kind === "blocked") {
      return;
    }
    const runId = crypto.randomUUID();
    runView = { s: "submitted", runId, at: Date.now() };
    send({ type: "submit", runId, sql: text, cache });
  }

  function cancel(): void {
    if (runView.s === "running" && runView.cancel.kind === "not-requested") {
      send({ type: "cancel", runId: runView.runId });
      runView = { ...runView, cancel: { kind: "requested", at: Date.now() } };
    }
  }

  function clearCache(): void {
    if (clearOpen.kind === "open" && cacheView.kind === "known") {
      cacheView = { kind: "clearing", stats: cacheView.stats, since: Date.now() };
      send({ type: "clear-cache" });
    }
  }

  /**
   * Follow one accepted run through its manifest until it is terminal. Each read is applied only
   * while this run is still the current, non-terminal one. A manifest that cannot be read is
   * retried: the worker replaces it atomically on every heartbeat, and a read that straddles the
   * swap fails with NotReadableError or NotFoundError; a manifest just created is empty until its
   * first write lands. Only a failure lasting STALE_MS is real.
   */
  function poll(
    runId: string,
    key: string,
    manifestRunId: string,
    source: "fresh" | "cache",
  ): void {
    let troubleSince: { kind: "none" } | { kind: "since"; at: number } = { kind: "none" };
    const later = (): void => {
      setTimeout(() => {
        void tick();
      }, UI_POLL_MS);
    };
    const tick = async (): Promise<void> => {
      const read = await readManifest(key, manifestRunId);
      const current = activeRun(runId);
      if (current.kind === "none") {
        return;
      }
      const cancel =
        current.run.s === "submitted" ? { kind: "not-requested" as const } : current.run.cancel;
      switch (read.kind) {
        case "busy":
        case "removed":
        case "invalid": {
          // "invalid" too: a manifest that was just created is empty until its first write lands.
          const since = troubleSince.kind === "since" ? troubleSince.at : Date.now();
          troubleSince = { kind: "since", at: since };
          if (Date.now() - since <= STALE_MS) {
            later();
          } else if (read.kind === "removed") {
            failRun(runId, { kind: "removed" });
          } else if (read.kind === "invalid") {
            failRun(
              runId,
              internal(`manifest invalid for ${String(STALE_MS / 1000)} s (${read.detail})`),
            );
          } else {
            failRun(runId, internal(`manifest unreadable for ${String(STALE_MS / 1000)} s`));
          }
          return;
        }
        case "unreadable":
          failRun(runId, internal(`manifest unreadable (${read.detail})`));
          return;
        case "ok":
          break;
      }
      troubleSince = { kind: "none" };
      const m = read.m;
      switch (m.state) {
        case "running":
          runView = { s: "running", runId, key, m, cancel };
          later();
          return;
        case "failed":
          runView = { s: "failed", runId, from: "manifest", m };
          return;
        case "cancelled":
          runView = { s: "cancelled", runId, how: "engine-stopped", m };
          return;
        case "done": {
          const page: LoadingPage = { s: "loading", page: 0, since: Date.now() };
          runView = { s: "done", runId, source, m, page, cancel };
          void loadPage(runId, m, page);
          return;
        }
      }
    };
    void tick();
  }

  /**
   * Read one page of the shown result from browser storage into the view. The read is applied
   * only while `loading` is still the view's page, so a page of an earlier run or an earlier
   * click can never replace the one asked for last.
   */
  async function loadPage(runId: string, m: DoneManifest, loading: LoadingPage): Promise<void> {
    const t0 = performance.now();
    const read = await readPage(m, loading.page * PAGE_ROWS, PAGE_ROWS);
    const readMs = performance.now() - t0;
    if (runView.s !== "done" || runView.runId !== runId || runView.page !== loading) {
      return;
    }
    // Another tab deleted it (Clear cache, a startup sweep, a fresh run of the same SQL): the whole
    // result is gone, so the RUN line, the header and the pager must all stop saying Done.
    if (read.kind === "removed") {
      runView = { s: "discarded", runId, why: "removed-elsewhere", rows: m.rowsStored };
      return;
    }
    const page: PageView =
      read.kind === "ok"
        ? { s: "shown", page: loading.page, table: read.table, skip: read.skip, readMs }
        : {
            s: "failed",
            page: loading.page,
            error:
              read.kind === "incomplete"
                ? { kind: "incomplete", size: read.size, expected: m.bytesStored }
                : read,
          };
    runView = { ...runView, page };
  }

  // -------------------------------------------------------------------------------------------
  // Buttons
  // -------------------------------------------------------------------------------------------

  const ENGINE_BUTTONS: Record<EngineAction, string> = {
    "restart-engine": "Restart engine",
    "reset-engine": "Restart engine — temp tables & settings are lost",
    reattach: "Reattach",
    retry: "Retry — start a new engine",
  };
  const RUN_BUTTONS: Record<RunAction, string> = {
    cancel: "Cancel",
    "force-stop": "Force stop — restarts engine; temp tables & settings are lost",
    "run-fresh": "Run fresh",
    "restart-engine": "Restart engine — temp tables & settings are lost",
  };

  function onRunAction(action: RunAction): void {
    switch (action) {
      case "cancel":
        cancel();
        return;
      case "force-stop":
        restartEngine();
        return;
      case "run-fresh":
        // The button is on the CACHED result's line, so it re-runs that result's SQL, even when
        // the editor has changed since.
        if (runView.s === "done") {
          run(runView.m.sqlNormalized, "bypass");
        }
        return;
      case "restart-engine":
        restartEngine();
        return;
    }
  }

  function showPage(page: number): void {
    if (runView.s === "done" && runView.page.s !== "loading") {
      const loading: LoadingPage = {
        s: "loading",
        page: Math.min(Math.max(0, page), pageCount(runView.m.rowsStored) - 1),
        since: Date.now(),
      };
      runView = { ...runView, page: loading };
      void loadPage(runView.runId, runView.m, loading);
    }
  }

  function insert(text: string): void {
    if (editor.kind === "ready") {
      editor.api.insert(text);
    }
  }
</script>

<div class="console">
  <header class="line">
    <div class="status" role="status" id="engine-status">
      <span class="tag">ENGINE</span>
      <span class="text">{engineStatus.text}</span>
      {#if engineStatus.detail.kind === "pre"}
        <pre>{engineStatus.detail.text}</pre>
      {/if}
    </div>
    {#each engineStatus.actions as action (action)}
      <button type="button" onclick={restartEngine}>{ENGINE_BUTTONS[action]}</button>
    {/each}
  </header>

  <nav class="tree" aria-label="Lake catalog">
    <h2>
      Lake <span class="hint">(click a name to insert it)</span>
      {#if engineView.s === "lake-changed"}
        <span class="hint">(lake was republished; reattach to refresh)</span>
      {/if}
    </h2>
    {#if engineView.s === "failed"}
      <p class="hint">Catalog unavailable — engine failed (see ENGINE line)</p>
    {:else if (engineView.s === "ready" || engineView.s === "lake-changed") && catalog.kind === "loaded"}
      <Tree nodes={catalog.nodes} quoteWords={catalog.quoteWords} onInsert={insert} />
    {:else}
      <p class="hint">Catalog appears when the engine is ready</p>
    {/if}
  </nav>

  <main class="work">
    <Editor
      {completion}
      onRun={() => {
        run(sql, "use");
      }}
      onChange={(text: string) => {
        sql = text;
      }}
      onReady={(api: EditorApi) => {
        editor = { kind: "ready", api };
      }}
    />
    <div class="runbar">
      <button
        type="button"
        class="run"
        disabled={runOpen.kind === "blocked"}
        onclick={() => {
          run(sql, "use");
        }}>Run <kbd>{modKey}+Enter</kbd></button
      >
      <span class="hint">
        {runOpen.kind === "blocked"
          ? runOpen.reason
          : "Runs the whole editor; only the last statement's result is shown."}
      </span>
    </div>

    <section class="line runline">
      <div class="status" role="status" id="run-status">
        <span class="tag">RUN</span>
        <span class="text">{runStatus.text}</span>
        {#if runStatus.detail.kind === "pre"}
          <pre>{runStatus.detail.text}</pre>
        {/if}
      </div>
      {#each runStatus.actions as action (action)}
        <button
          type="button"
          onclick={() => {
            onRunAction(action);
          }}>{RUN_BUTTONS[action]}</button
        >
      {/each}
    </section>

    {#if runView.s === "done"}
      {#key runView.runId}
        <Results run={runView} editorText={sql} {now} onPage={showPage} />
      {/key}
    {/if}
  </main>

  <footer class="line cachebar">
    <span>{cacheLine(cacheView, engineView, now)}</span>
    <button type="button" disabled={clearOpen.kind === "blocked"} onclick={clearCache}
      >Clear cache</button
    >
    {#if clearOpen.kind === "blocked"}
      <span class="hint">{clearOpen.reason}</span>
    {/if}
    {#if cacheView.kind === "known" && cacheView.cleared.kind === "yes"}
      <span>{clearedNote(cacheView.cleared)}</span>
    {/if}
  </footer>
</div>

<style>
  :global(html, body) {
    margin: 0;
    height: 100%;
  }
  :global(body) {
    font:
      14px/1.4 system-ui,
      sans-serif;
    color: #1a1a1a;
    background: #fff;
  }
  :global(pre, code, kbd) {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  }
  .console {
    display: grid;
    grid-template-columns: minmax(16rem, 22rem) 1fr;
    grid-template-rows: auto 1fr auto;
    grid-template-areas: "engine engine" "tree work" "cache cache";
    height: 100vh;
  }
  .line {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
  }
  header {
    grid-area: engine;
    border-bottom: 1px solid #ccc;
    background: #f6f6f6;
  }
  .status {
    flex: 0 1 auto;
    min-width: 0;
  }
  .tag {
    font-weight: 700;
    margin-right: 0.5rem;
  }
  .text {
    overflow-wrap: anywhere;
  }
  /* Verbatim errors never wrap: DuckDB's caret line must stay under the LINE it points into. */
  pre {
    margin: 0.3rem 0 0;
    padding: 0.4rem 0.5rem;
    background: #fff4f4;
    border: 1px solid #e0b4b4;
    white-space: pre;
    overflow-x: auto;
  }
  .tree {
    grid-area: tree;
    overflow: auto;
    border-right: 1px solid #ccc;
    padding: 0.5rem 0.75rem;
  }
  h2 {
    font-size: 1rem;
    margin: 0 0 0.4rem;
  }
  .hint {
    color: #555;
    font-weight: 400;
  }
  .work {
    grid-area: work;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    padding: 0.5rem 0.75rem;
    min-width: 0;
    overflow: auto;
  }
  .runbar {
    display: flex;
    align-items: baseline;
    gap: 0.75rem;
  }
  .runline {
    padding: 0.4rem 0;
    border-top: 1px solid #ccc;
  }
  footer {
    grid-area: cache;
    border-top: 1px solid #ccc;
    background: #f6f6f6;
  }
  button {
    font: inherit;
    padding: 0.15rem 0.6rem;
  }
  kbd {
    font-size: 0.85em;
    color: #444;
  }
</style>
