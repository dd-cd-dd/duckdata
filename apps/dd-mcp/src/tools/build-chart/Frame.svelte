<script lang="ts">
  // The agent's chart inside a boundary: an error while it is drawn, or later (a hover), is
  // handed to `onerror` and shown in its place, rather than breaking the view.
  import type { Component } from "svelte";
  import type { ChartProps } from "./chart";

  let {
    Chart,
    data,
    columns,
    onerror,
  }: ChartProps & { Chart: Component<ChartProps>; onerror: (error: unknown) => void } = $props();
</script>

<svelte:boundary {onerror}>
  <Chart {data} {columns} />
  {#snippet failed(error)}
    <pre class="failed" role="alert">{error instanceof Error
        ? `${error.name}: ${error.message}`
        : String(error)}</pre>
  {/snippet}
</svelte:boundary>

<style>
  .failed {
    white-space: pre-wrap;
    color: #b42318;
  }
</style>
