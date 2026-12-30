<script module lang="ts">
  /** The side in px of a nil square in a zero band, and the step from one to the next. */
  export const SQUARE = 6;
  export const SQUARE_STEP = 8;
</script>

<script lang="ts">
  import { ink } from "../../palette";
  import { COLOUR } from "./data";

  // Zero has no place on a log axis: the firms at zero sit in this shaded band under the axis (for a
  // log y) or left of it (for a log x), ticked "0". A firm that named no client is a square in
  // COLOUR.nil in it; the chart places the squares and may hand them over to be drawn. An SVG group
  // for inside a chart's <Svg>.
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
    /** Where its "0" goes: left of the band's middle (a band under a log y axis), below it (a band beside a log x axis), or nowhere. */
    tick?: "left" | "below" | "none";
    /** The centres of the firms at zero, each drawn as a square of `SQUARE` px in COLOUR.nil. */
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
