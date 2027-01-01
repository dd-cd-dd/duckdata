<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip of a chart that places its own: beside the point (x, y) it describes, `gap` px to
  // its right where it fits, else to its left, its middle level with the point but kept inside the
  // chart's box. Its parent is the chart's `relative` box, `width` by `height` px.
  let {
    x,
    y,
    gap,
    width,
    height,
    children,
  }: {
    x: number;
    y: number;
    gap: number;
    width: number;
    height: number;
    children: Snippet;
  } = $props();

  // 0 until measured, and at the left meanwhile: where it stuck out of the page, a phone scrolled the
  // page from under the finger that asked for it, and the tap was lost.
  let w = $state(0);
  let h = $state(0);
</script>

<div
  class="font-chart on-white pointer-events-none absolute z-10 w-max max-w-80 rounded border border-hairline px-2.5 py-2 text-xs"
  bind:clientWidth={w}
  bind:clientHeight={h}
  style:left="{w === 0
    ? 0
    : x + gap + w <= width
      ? x + gap
      : Math.max(0, Math.min(width - w, x - gap - w))}px"
  style:top="{Math.max(0, Math.min(height - h, y - h / 2))}px"
>
  {@render children()}
</div>
