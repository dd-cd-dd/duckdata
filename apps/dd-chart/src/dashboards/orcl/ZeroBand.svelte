<script module lang="ts">
  /** The side in px of a nil square, and the step from one to the next. */
  export const SQUARE = 6;
  export const SQUARE_STEP = 8;
</script>

<script lang="ts">
  import { ink } from "../../palette";
  import { COLOUR } from "./data";

  // Zero has no place on a log axis: the firms at zero sit in this shaded band under a log y axis or
  // left of a log x one. An SVG group for inside a chart's <Svg>.
  let {
    x,
    y,
    width,
    height,
    tick = "left",
    squares = [],
  }: {
    /** The band, in the plot's px. */
    x: number;
    y: number;
    width: number;
    height: number;
    /** Where its "0" goes. */
    tick?: "left" | "below" | "none";
    /** The centres of the firms at zero. */
    squares?: readonly { readonly x: number; readonly y: number }[];
  } = $props();
</script>

<g class="zero-band">
  <rect {x} {y} width={Math.max(0, width)} height={Math.max(0, height)} fill={ink.wash} />
  {#if tick === "left"}
    <text x={x - 7} y={y + height / 2} dy="0.32em" text-anchor="end" class="tick">0</text>
  {:else if tick === "below"}
    <text x={x + width / 2} y={y + height + 16} text-anchor="middle" class="tick">0</text>
  {/if}
  {#each squares as square, i (i)}
    <rect
      x={square.x - SQUARE / 2}
      y={square.y - SQUARE / 2}
      width={SQUARE}
      height={SQUARE}
      fill={COLOUR.nil}
    />
  {/each}
</g>
