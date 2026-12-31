<script module lang="ts">
  /** The `classes` of a LayerChart `Tooltip.Root`, so its box is this one: LayerChart's own has no background in the production build. */
  export const ROOT = {
    container: "on-white bg-surface! text-ink text-xs border border-hairline",
  } as const;
</script>

<script lang="ts">
  import type { Snippet } from "svelte";

  // The tooltip of a chart that places its own: `gap` px right of the point (x, y) where it fits,
  // else left of it, and kept inside its parent, the chart's `relative` box of `width` by `height` px.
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
  class="font-chart on-white pointer-events-none absolute z-10 w-max max-w-80 rounded border border-hairline px-2.5 py-2 text-xs"
  bind:clientWidth={w}
  bind:clientHeight={h}
  style:left="{x + gap + w <= width ? x + gap : Math.max(0, Math.min(width - w, x - gap - w))}px"
  style:top="{Math.max(0, Math.min(height - h, y - h / 2))}px"
>
  {@render children()}
</div>
