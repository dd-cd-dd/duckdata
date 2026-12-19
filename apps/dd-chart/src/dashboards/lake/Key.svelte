<script lang="ts">
  import type { Lake } from "./hierarchy";
  import Swatch from "./Swatch.svelte";

  // The page's one colour key: hue is the source, lightness the dataset, hatching the raw layer.
  let { lake }: { lake: Lake } = $props();
</script>

<div
  class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
  aria-label="Colour key"
  role="group"
>
  {#each lake.sources as source (source)}
    <span class="inline-flex items-center gap-1.5">
      <Swatch paint={lake.paint(["", source])} />
      <span class="font-mono">{source}</span>
    </span>
  {/each}
  <span class="text-secondary">darker to lighter: a source's datasets</span>
  <span class="inline-flex items-center gap-1.5">
    <Swatch paint={{ fill: "#8c8c8c", ink: "#191919", raw: false }} />
    data layer
  </span>
  <span class="inline-flex items-center gap-1.5">
    <Swatch paint={{ fill: "#8c8c8c", ink: "#191919", raw: true }} />
    raw layer
  </span>
</div>
