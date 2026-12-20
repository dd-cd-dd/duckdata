<script lang="ts">
  import type { Lake } from "./hierarchy";
  import Swatch from "./Swatch.svelte";

  // The page's one colour key: colour is the source, hatching the raw layer.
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
  <span class="inline-flex items-center gap-1.5">
    <Swatch paint={lake.paint(["data"])} />
    data layer
  </span>
  <span class="inline-flex items-center gap-1.5">
    <Swatch paint={lake.paint(["raw"])} />
    raw layer
  </span>
</div>
