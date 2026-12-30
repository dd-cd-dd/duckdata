<script lang="ts">
  import type { Snippet } from "svelte";
  import { place, type Box } from "./layout";

  // The dashboard's tooltip box (../Tip.svelte), placed by this map's own rule: beside the box it
  // describes, or below or above it where no side has room, and off the tiles in `keep` where it
  // can be. Its parent is the chart's `relative` box, `width` by `height` px.
  let {
    anchor,
    gap,
    keep = [],
    width,
    height,
    children,
  }: {
    /** What the tooltip describes: a tile, or a point (a box of no size). */
    anchor: Box;
    gap: number;
    /** Boxes the tooltip should leave in view. */
    keep?: readonly Box[];
    width: number;
    height: number;
    children: Snippet;
  } = $props();

  let w = $state(0);
  let h = $state(0);
  const at = $derived(place(anchor, gap, { w, h }, { w: width, h: height }, keep));
</script>

<div
  class="font-chart on-white pointer-events-none absolute z-10 w-max max-w-80 rounded border border-hairline px-2.5 py-2 text-xs"
  bind:offsetWidth={w}
  bind:offsetHeight={h}
  style:left="{at.x}px"
  style:top="{at.y}px"
>
  {@render children()}
</div>
