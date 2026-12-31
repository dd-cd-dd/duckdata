<script module lang="ts">
  /**
   * The `classes` of a LayerChart `Tooltip.Root`, so its box is this one: solid white with black ink.
   * LayerChart's own background is 90% opaque at best, and none at all in the production build.
   */
  export const ROOT = {
    container: "on-white bg-surface! text-ink text-xs border border-hairline",
  } as const;
</script>

<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip of a chart that places its own: beside the point (x, y) it describes, `gap` px to
  // its right where it fits, else to its left, its middle level with the point but kept inside the
  // chart's box. Its parent is the chart's `relative` box, `width` by `height` px. A LayerChart chart
  // uses `Tooltip.Root classes={ROOT}` instead.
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
