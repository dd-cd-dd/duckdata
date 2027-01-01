<script lang="ts">
  import type { Lake } from "./hierarchy";
  import { paintOf } from "./palette";
  import Swatch from "./Swatch.svelte";

  // The page's one colour key: colour is the source, hatching the raw layer.
  let { lake }: { lake: Lake } = $props();
  const sources = $derived(
    [...new Set(lake.root.children.flatMap((l) => l.children.map((s) => s.name)))].sort(),
  );
</script>

<div
  class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
  aria-label="Colour key"
  role="group"
>
  {#each sources as source (source)}
    <span class="inline-flex items-center gap-1.5">
      <Swatch paint={paintOf(["", source])} />
      <span class="font-mono">{source}</span>
    </span>
  {/each}
  {#each ["data", "raw"] as layer (layer)}
    <span class="inline-flex items-center gap-1.5">
      <Swatch paint={paintOf([layer])} />
      {layer} layer
    </span>
  {/each}
</div>
