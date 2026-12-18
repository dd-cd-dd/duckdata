<script lang="ts">
  // The query, the warnings the model read, then the chart it checked, drawn again over the same
  // rows as an SVG: one view as wide as the sidebar unless the spec gives a width, in the host's
  // theme (vega.ts draws in the page's colour). Its listeners stop when the next call replaces it.
  import { draw } from "../vega";
  import type { Chart } from "./build_chart";

  let { shown }: { shown: Chart } = $props();
  let failed = $state<string>();

  const chart = (target: HTMLElement): (() => void) => {
    let gone = false;
    let finalize = (): void => undefined;
    draw(shown.spec, shown.result, target).then(
      (drawn) => {
        if (gone) drawn.finalize();
        else finalize = drawn.finalize;
      },
      (error: unknown) => {
        failed = error instanceof Error ? error.message : String(error);
      },
    );
    return () => {
      gone = true;
      finalize();
    };
  };
</script>

<div class="view">
  <pre class="sql">{shown.sql}</pre>
  {#each shown.warnings as warning, i (i)}
    <p class="note">Warning: {warning}</p>
  {/each}
  {#if failed !== undefined}
    <pre class="failed" role="alert">{failed}</pre>
  {/if}
  <div class="chart" {@attach chart}></div>
</div>

<style>
  .sql {
    max-height: 8em;
    overflow: auto;
    margin-bottom: 6px;
    padding: 6px 8px;
    border-radius: 4px;
    background: var(--color-background-secondary, color-mix(in srgb, GrayText 10%, transparent));
  }
  .failed {
    color: var(--color-text-danger, #c00);
  }
  .chart {
    width: 100%;
  }
</style>
