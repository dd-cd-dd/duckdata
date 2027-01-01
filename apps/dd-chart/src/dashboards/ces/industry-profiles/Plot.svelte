<script lang="ts">
  // Everything drawn inside the Chart: axes, bubbles, labels and the tooltip.
  import { Axis, Svg, Tooltip, getChartContext } from "layerchart";
  import type { ScaleContinuousNumeric } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatDollars } from "../format";
  import Stepper from "../Stepper.svelte";
  import Tip, { ROOT } from "../Tip.svelte";
  import {
    MEASURES,
    MEASURE_KEYS,
    placeLabels,
    written,
    type Circle,
    type Pair,
    type Point,
  } from "./model";

  let {
    pair,
    xScale,
    yScale,
    group,
  }: {
    pair: Pair;
    xScale: ScaleContinuousNumeric<number, number>;
    yScale: ScaleContinuousNumeric<number, number>;
    /** The name of the sector group singled out in the key, or "". */
    group: string;
  } = $props();

  const context = getChartContext<Point>();
  const sx = $derived(MEASURES[pair.x]);
  const sy = $derived(MEASURES[pair.y]);
  const ticksOf = (list: readonly number[] | undefined, scale: typeof xScale) => {
    const [lo = 0, hi = 0] = scale.domain();
    return list?.filter((t) => t >= lo && t <= hi) ?? scale.ticks(6);
  };
  const circles = $derived.by((): Circle[] => {
    const xs = xScale.copy().range([0, context.width]);
    const ys = yScale.copy().range([context.height, 0]);
    const maxRadius = Math.max(14, Math.min(30, context.width / 28));
    const maxJobs = pair.points[0]?.industry.jobs ?? 1;
    return pair.points.map((point) => ({
      point,
      x: xs(point.x),
      y: ys(point.y),
      r: Math.max(2.5, maxRadius * Math.sqrt(point.industry.jobs / maxJobs)),
    }));
  });
  const hovered = $derived(circles.find((c) => c.point === context.tooltip.data));
  const labels = $derived(placeLabels(circles, context.width, context.height));
  const opacity = (c: Circle) => (group === "" || c.point.industry.group.name === group ? 1 : 0.12);
</script>

<Svg>
  <Axis
    placement="bottom"
    grid
    rule
    tickMarks={false}
    ticks={ticksOf(sx.logTicks, xScale)}
    format={sx.tick ?? sx.format}
    classes={{ tickLabel: "tick" }}
  />
  <Axis
    placement="left"
    grid
    rule
    tickMarks={false}
    ticks={ticksOf(sy.logTicks, yScale)}
    format={sy.tick ?? sy.format}
    classes={{ tickLabel: "tick" }}
  />
  <text x={context.width / 2} y={context.height + 40} text-anchor="middle" class="axis-title"
    >{sx.axis}</text
  >
  <text x={-context.padding.left} y="-16" class="axis-title">{sy.axis}</text>
  {#each circles as c (c.point.industry.code)}
    <g
      style:transform="translate({c.x}px, {c.y}px)"
      opacity={opacity(c)}
      class="motion-safe:transition-[transform,opacity] motion-safe:duration-500"
    >
      <circle
        r={c.r}
        fill={c.point.industry.group.colour}
        stroke={ink.surface}
        stroke-width="0.75"
      />
    </g>
  {/each}
  {#if hovered}
    <circle
      cx={hovered.x}
      cy={hovered.y}
      r={hovered.r + 3}
      fill="none"
      stroke={ink.primary}
      stroke-width="2"
      pointer-events="none"
    />
  {/if}
  {#each labels as l (l.circle.point.industry.code)}
    <text
      x={l.x}
      y={l.y}
      dy="0.35em"
      text-anchor={l.anchor}
      class="mark-label"
      fill={ink.primary}
      opacity={opacity(l.circle)}
      paint-order="stroke"
      stroke={ink.surface}
      stroke-width="3"
      stroke-linejoin="round"
      pointer-events="none">{l.text}</text
    >
  {/each}
</Svg>
<Stepper
  items={pair.points.toSorted((a, b) => a.x - b.x || a.y - b.y)}
  label="Industry, in order of {sx.label.toLowerCase()}"
  describe={({ industry, x, y }: Point) =>
    `${industry.name}: ${sx.label} ${sx.format(x)}, ${sy.label} ${sy.format(y)}`}
/>
<Tooltip.Root x="data" y="data" xOffset={14} yOffset={14} classes={ROOT}>
  {#snippet children({ data: { industry } }: { data: Point })}
    <Tip
      title={industry.name}
      swatch={industry.group.colour}
      sub={industry.sector}
      facts={[
        ...MEASURE_KEYS.map((m) => ({
          label: MEASURES[m].label,
          value: written(industry.values[m], MEASURES[m].format, "not published"),
          strong: m === pair.x || m === pair.y,
        })),
        { label: "Weekly pay", value: written(industry.weekly, formatDollars, "not published") },
      ]}
      width={288}
    />
  {/snippet}
</Tooltip.Root>
