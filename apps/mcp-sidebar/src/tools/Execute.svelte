<script lang="ts">
  // The code, what its answer left out, the console's entries, then each tool call it made in
  // call order, as that tool's own View (build_chart's chart) or why it failed, and the value it
  // returned. A call's View is drawn only while open, so a loop of a hundred queries stays light:
  // a chart and a failure start open, the rest closed.
  import { cut, pretty, toJson } from "../sandbox";
  import type { Ran } from "./execute";

  let { args, shown }: { args: { code: string }; shown: Ran } = $props();
  /** Each call the user opened or closed, by its place in the calls. */
  let toggled = $state<Record<number, boolean>>({});
  /** A call's arguments as JSON: they came by structured clone, so may hold a bigint or a cycle. */
  const printed = (called: unknown): string =>
    cut(JSON.stringify(toJson(called, false, "args") ?? null), 300);
</script>

<div class="view">
  <pre class="code">{args.code}</pre>
  {#each shown.output.notes as note, i (i)}
    <p class="note">{note}</p>
  {/each}
  {#if shown.output.logs.length > 0}
    <div class="logs">
      {#each shown.output.logs as { level, text }, i (i)}
        <pre class={level}>{text}</pre>
      {/each}
    </div>
  {/if}
  {#each shown.calls as { tool, args: called, ms, answer }, i (i)}
    {@const open = toggled[i] ?? (tool === "build_chart" || answer.isError)}
    <details
      {open}
      ontoggle={(event) => {
        toggled[i] = event.currentTarget.open;
      }}
    >
      <summary class="prompt">
        {tool}
        {printed(called)} <span class="muted">{ms} ms</span>
      </summary>
      {#if open}
        {#if answer.isError}
          <pre class="failed">{answer.text}</pre>
        {:else}
          <section {@attach answer.draw}></section>
        {/if}
      {/if}
    </details>
  {/each}
  {#if shown.output.result === undefined}
    <p class="note">Returned nothing.</p>
  {:else}
    <p class="prompt">Returned</p>
    <pre class="result">{pretty(shown.output.result)}</pre>
  {/if}
</div>

<style>
  .view {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .code,
  .result {
    max-height: 16em;
    overflow: auto;
    padding: 6px 8px;
    border-radius: 4px;
    background: var(--color-background-secondary, color-mix(in srgb, GrayText 10%, transparent));
  }
  .logs {
    max-height: 12em;
    overflow: auto;
    padding: 4px 8px;
    border-left: 2px solid var(--line);
  }
  .warn {
    color: var(--color-text-warning, #a60);
  }
  .error,
  .failed {
    color: var(--color-text-danger, #c00);
  }
  .debug {
    color: var(--muted);
  }
  details {
    border-top: 1px solid var(--line);
    padding-top: 4px;
  }
  summary {
    cursor: pointer;
  }
  section {
    max-height: 70vh;
    overflow: auto;
  }
  p.prompt {
    margin: 0;
  }
</style>
