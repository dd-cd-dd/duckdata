<script lang="ts">
  // The sidebar's frame: the engine's state, then the latest call's View, which opens with its own
  // header line; while it runs or when it failed, the call as the model wrote it. Each call
  // replaces the one before. The :global styles are the views' shared vocabulary.
  import { sidebar } from "./calls.svelte";
  import { booted } from "./engine";
</script>

<header>
  <strong>duckdata</strong>
  <span class="engine">
    {#await booted}starting DuckDB…{:then version}DuckDB {version}{:catch}DuckDB failed to start{/await}
  </span>
</header>
<main>
  {#await booted catch error}
    <pre class="failed" role="alert">{error}</pre>
  {/await}
  {#if sidebar.latest === undefined}
    <p class="note">Ask Claude about the duckdata lake: its tools draw their latest answer here.</p>
  {:else}
    {@const call = sidebar.latest}
    {#key call.id}
      {#if call.state.kind !== "done"}
        <p class="prompt">{call.name} {JSON.stringify(call.args)}</p>
      {/if}
      {#if call.state.kind === "running"}
        <p class="note" role="status">Running…</p>
      {:else if call.state.kind === "failed"}
        <pre class="failed" role="alert">{call.state.text}</pre>
      {:else}
        <section {@attach call.state.draw}></section>
      {/if}
    {/key}
  {/if}
</main>

<style>
  :global(:root) {
    --muted: var(--color-text-secondary, GrayText);
    --line: var(--color-border-primary, color-mix(in srgb, GrayText 30%, transparent));
  }
  :global(html, body) {
    height: 100%;
  }
  :global(body) {
    margin: 0;
    display: flex;
    flex-direction: column;
    font: 13px/1.4 var(--font-sans, system-ui, sans-serif);
    color: var(--color-text-primary, CanvasText);
    background: var(--color-background-primary, Canvas);
  }
  :global(code, pre, .mono, .prompt, .note.next) {
    font: 12px/1.5 var(--font-mono, ui-monospace, monospace);
  }
  :global(pre) {
    margin: 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  /* A view's header: the call as a command line. */
  :global(.prompt) {
    margin: 0 0 4px;
    color: var(--muted);
    overflow-wrap: anywhere;
  }
  /* What an answer says besides its rows: left out, missed, where to look next. */
  :global(.note) {
    margin: 0 0 4px;
    color: var(--muted);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  /* A Next: call can name a hundred paths; it keeps to one line, whole in its title. */
  :global(.note.next) {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  :global(.muted) {
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  /* The lake's trees (show_tables, show_columns): a closed branch keeps to one line. */
  :global(.tree),
  :global(.tree ul) {
    list-style: none;
    margin: 0;
    padding-left: 0;
  }
  :global(.tree ul) {
    padding-left: 14px;
    border-left: 1px solid var(--line);
  }
  :global(.tree li) {
    margin: 2px 0;
  }
  :global(.tree summary) {
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  :global(.tree details[open] > summary) {
    white-space: normal;
  }
  header {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 12px;
    border-bottom: 1px solid var(--line);
  }
  .engine {
    margin-left: auto;
    color: var(--muted);
    font-size: 12px;
  }
  main {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 8px 12px;
  }
  section {
    flex: 1;
    min-height: 0;
    overflow: auto;
  }
  .failed {
    color: var(--color-text-danger, #c00);
  }
</style>
