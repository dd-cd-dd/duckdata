<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip: beside the point (x, y) it describes, `gap` px to its right where it fits,
  // else to its left, its middle level with the point but kept inside the chart's box.
  let {
    x,
    y,
    gap = 12,
    width,
    height,
    children,
  }: {
    x: number;
    y: number;
    gap?: number;
    width: number;
    height: number;
    children: Snippet;
  } = $props();

  let w = $state(0);
  let h = $state(0);
</script>

<div
  class="font-chart pointer-events-none absolute z-10 w-max max-w-80 rounded border border-[#e7e7e7] bg-white px-2.5 py-2 text-xs"
  bind:clientWidth={w}
  bind:clientHeight={h}
  style:left="{x + gap + w <= width ? x + gap : Math.max(0, Math.min(width - w, x - gap - w))}px"
  style:top="{Math.max(0, Math.min(height - h, y - h / 2))}px"
>
  {@render children()}
</div>
