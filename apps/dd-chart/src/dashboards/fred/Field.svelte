<script lang="ts">
  import type { Snippet } from "svelte";
  import { ink } from "../../palette";

  // A white plot area, in both schemes, for marks in the sequential ramp, whose middle shades are as
  // light as a dark figure. What is drawn in it takes its ink. It reaches past the plot, by `out` on
  // the right and 5 px elsewhere, to hold the marks on the plot's edge.
  let {
    x = 0,
    y = 0,
    width,
    height,
    out = 5,
    children,
  }: {
    x?: number;
    y?: number;
    width: number;
    height: number;
    out?: number;
    children: Snippet;
  } = $props();
</script>

<g class="on-white">
  <rect x={x - 5} y={y - 5} width={width + 5 + out} height={height + 10} fill={ink.surface} />
  {@render children()}
</g>
