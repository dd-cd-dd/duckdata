<script lang="ts" generics="T extends Bar">
  // A group of horizontal bars on one linear axis from zero, the value written at each bar's end:
  // LayerChart lays the group out and finds the bar under the pointer, the marks are plain SVG.
  import type { Snippet } from "svelte";
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import { formatCount, textWidth } from "../format";
  import { ROOT } from "../Tip.svelte";
  import { HATCH, RIGHT, type Bar } from "./bar";

  let {
    bars,
    max,
    gutter,
    label,
    tip,
  }: {
    bars: readonly T[];
    /** The end of the axis. */
    max: number;
    /** Width left of the plot for the bars' labels; 0 puts each label above its bar. */
    gutter: number;
    /** What the group shows, for a screen reader. */
    label: string;
    tip: Snippet<[T]>;
  } = $props();

  /** Names the hatches of this group, apart from any other group's on the page. */
  const uid = $props.id();
  const BAR = 18;
  const NAME = 18;
  /** Text that crosses a grid line stands on the background, not on the line. */
  const KNOCKED_OUT = "stroke-surface stroke-[3px] [paint-order:stroke]";
  let width = $state(0);
  const stacked = $derived(gutter === 0);
  /** Under each bar: a line for the step's words where the group has any, else a gap. */
  const after = $derived(bars.some((b) => b.note.length > 0) ? 21 : 8);
  const step = $derived((stacked ? NAME : 0) + BAR + after);
  const padding = $derived({ left: gutter, right: RIGHT, top: 2, bottom: 24 });
  const inner = $derived(bars.length * step - after);
  const ticks = $derived(scaleLinear().domain([0, max]).ticks(4).filter(Number.isInteger));
  /** The longest wording that fits in `room` px, else the shortest. */
  const fitted = (note: readonly string[], room: number): string =>
    note.find((words) => textWidth(words) <= room) ?? note.at(-1) ?? "";
</script>

<div
  class="font-chart"
  role="img"
  aria-label={label}
  bind:clientWidth={width}
  style:height="{inner + padding.top + padding.bottom}px"
>
  {#if width > 0}
    <!-- The bands are the rows: a bar and the label above it, parted by the line under each. -->
    <Chart
      data={[...bars]}
      y="id"
      yScale={scaleBand()
        .paddingInner(after / step)
        .paddingOuter(0)}
      yDomain={bars.map((b) => b.id)}
      xDomain={[0, max]}
      {padding}
      tooltipContext={{ mode: "band" }}
    >
      {#snippet children({ context })}
        {@const xs = scaleLinear().domain([0, max]).range([0, context.width])}
        {@const hovered = bars.find((b) => b === context.tooltip.data)}
        <Svg>
          <defs>
            {#each bars as b, i (b.id)}
              {#if b.texture === "hatched"}
                <pattern
                  id="{uid}-{i}"
                  width={HATCH.period}
                  height={HATCH.period}
                  patternUnits="userSpaceOnUse"
                  patternTransform="rotate(45)"
                >
                  <rect width={HATCH.period} height={HATCH.period} fill={HATCH.ground} />
                  <rect width={HATCH.stripe} height={HATCH.period} fill={b.colour} />
                </pattern>
              {/if}
            {/each}
          </defs>
          {#each ticks as t (t)}
            <line
              x1={xs(t)}
              x2={xs(t)}
              y1={0}
              y2={context.height + 4}
              stroke={t === 0 ? ink.axis : ink.hairline}
            />
            <text x={xs(t)} y={context.height + 18} text-anchor="middle" class="tick"
              >{formatCount(t)}</text
            >
          {/each}
          {#each bars as b, i (b.id)}
            {@const top = i * step + (stacked ? NAME : 0)}
            <!-- The value stands clear of the dashed end too, which is too narrow to hold it: in a
                 group of steps the values start where the bar above ends, not where their own does. -->
            {@const end = xs(Math.max(b.value, b.above))}
            {@const words = fitted(b.note, xs(b.above))}
            <g opacity={hovered === undefined || hovered === b ? 1 : 0.45}>
              {#if stacked}
                <text x="0" y={top - 6} class="mark-label {KNOCKED_OUT}" fill={ink.primary}
                  >{b.label}{#if b.mark !== ""}<tspan class="tick" dx="6">{b.mark}</tspan
                    >{/if}</text
                >
              {:else}
                <text
                  x="-10"
                  y={top + BAR / 2 - (b.mark === "" ? 0 : 7)}
                  dy="0.32em"
                  text-anchor="end"
                  class="mark-label"
                  fill={ink.primary}>{b.label}</text
                >
                {#if b.mark !== ""}
                  <text x="-10" y={top + BAR / 2 + 7} dy="0.32em" text-anchor="end" class="tick"
                    >{b.mark}</text
                  >
                {/if}
              {/if}
              <rect
                x={0.5}
                y={top + 0.5}
                width={Math.max(1, xs(b.value) - 1)}
                height={BAR - 1}
                fill={b.texture === "solid"
                  ? b.colour
                  : b.texture === "hollow"
                    ? ink.hollow
                    : `url(#${uid}-${String(i)})`}
                stroke={b.colour}
              />
              {#if b.above > b.value}
                <!-- What the step from the bar above took away. -->
                <rect
                  x={xs(b.value)}
                  y={top + 0.5}
                  width={xs(b.above) - xs(b.value)}
                  height={BAR - 1}
                  fill="none"
                  stroke={ink.mixed}
                  stroke-dasharray="2 2"
                />
              {/if}
              <text
                x={end + 6}
                y={top + BAR / 2}
                dy="0.32em"
                class="mark-label tabular-nums"
                font-weight="600"
                fill={ink.primary}>{formatCount(b.value)}</text
              >
              {#if words !== ""}
                {@const fits = textWidth(words) <= xs(b.above)}
                <text
                  x={fits ? xs(b.above) : 0}
                  y={top - (stacked ? NAME : 0) - after / 2}
                  dy="0.32em"
                  text-anchor={fits ? "end" : "start"}
                  class="tick {KNOCKED_OUT}">{words}</text
                >
              {/if}
            </g>
          {/each}
        </Svg>
        <Tooltip.Root x="pointer" y="pointer" xOffset={14} yOffset={14} classes={ROOT}>
          {#snippet children({ data }: { data: T })}
            {@render tip(data)}
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  {/if}
</div>
