<script lang="ts">
  import { ink } from "../../palette";
  import { MISSING_QUARTER_LABEL } from "./data";

  // The quarter no firm's page shows: the page's one hatch, over whatever cannot be drawn for want
  // of it. An SVG group for inside a chart's <Svg>.
  let {
    x,
    y = 0,
    width,
    height,
    label = true,
    labelX,
    labelY,
    anchor = "middle",
  }: {
    /** The hatched box, in the plot's px. */
    x: number;
    y?: number;
    width: number;
    height: number;
    /** Whether its label is written: once a chart, where two boxes are drawn. */
    label?: boolean;
    /** Where the label's baseline starts, ends or is centred: 6 px above the box's middle unless given. */
    labelX?: number;
    labelY?: number;
    anchor?: "start" | "middle" | "end";
  } = $props();

  const hatch = $props.id();
</script>

<g class="missing-quarter" pointer-events="none">
  <defs>
    <pattern
      id={hatch}
      width="5"
      height="5"
      patternUnits="userSpaceOnUse"
      patternTransform="rotate(45)"
    >
      <line x1="0.75" y1="0" x2="0.75" y2="5" stroke={ink.hairline} stroke-width="1.5" />
    </pattern>
  </defs>
  <rect {x} {y} width={Math.max(0, width)} height={Math.max(0, height)} fill="url(#{hatch})" />
  {#if label}
    <text
      x={labelX ?? x + width / 2}
      y={labelY ?? y - 6}
      text-anchor={anchor}
      class="mark-label"
      fill={ink.secondary}
      stroke={ink.surface}
      stroke-width="3"
      stroke-linejoin="round"
      paint-order="stroke">{MISSING_QUARTER_LABEL}</text
    >
  {/if}
</g>
