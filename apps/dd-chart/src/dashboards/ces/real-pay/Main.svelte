<script lang="ts">
  // Total private's production workers, three series indexed to the peak year: real hourly pay,
  // weekly hours and real weekly pay, which is the product of the other two.
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatDollars, formatHours } from "../format";
  import Tip, { ROOT } from "../Tip.svelte";
  import { index, type RealPay, type Year } from "./model";

  let { pay }: { pay: RealPay } = $props();

  type Measure = "weekly" | "hourly" | "hours";
  const COLOR: Readonly<Record<Measure, string>> = {
    weekly: palette.categorical[0],
    hourly: palette.categorical[1],
    hours: palette.categorical[2],
  };
  const SERIES: readonly { readonly key: Measure; readonly label: string }[] = [
    { key: "weekly", label: "Weekly pay" },
    { key: "hourly", label: "Hourly pay" },
    { key: "hours", label: "Weekly hours" },
  ];

  const years = $derived(pay.total.years);
  const base = $derived(pay.base);
  const value = (y: Year, key: Measure): number => index(y[key], base[key]);
  const values = $derived(years.flatMap((y) => SERIES.map((s) => value(y, s.key))));
  const yDomain = $derived<[number, number]>([
    Math.floor(Math.min(...values) / 10) * 10,
    Math.ceil(Math.max(...values) / 10) * 10,
  ]);
  const xDomain = $derived<[number, number]>([pay.first.year, pay.last.year]);
  const yTicks = $derived(scaleLinear().domain(yDomain).ticks(5));
  const padding = { left: 36, right: 92, top: 30, bottom: 28 };
</script>

<div class="font-chart h-[340px] sm:h-[380px]">
  <Chart
    data={[...years]}
    x="year"
    y="weekly"
    {xDomain}
    {yDomain}
    {padding}
    tooltipContext={{ mode: "bisect-x" }}
  >
    {#snippet children({ context })}
      {@const xs = scaleLinear().domain(xDomain).range([0, context.width])}
      {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
      {@const path = (key: Measure) =>
        years
          .map(
            (y, i) =>
              `${i === 0 ? "M" : "L"}${xs(y.year).toFixed(1)},${ys(value(y, key)).toFixed(1)}`,
          )
          .join("")}
      {@const hovered = years.find((y) => y === context.tooltip.data)}
      {@const regained = pay.regained}
      <Svg>
        <Axis
          placement="left"
          grid
          tickMarks={false}
          ticks={yTicks}
          format={(t: number) => String(t)}
          classes={{ tickLabel: "tick" }}
        />
        <Axis
          placement="bottom"
          rule
          ticks={context.width < 520 ? 3 : 6}
          format={(t: number) => String(t)}
          classes={{ tickLabel: "tick" }}
        />
        <line x1={0} x2={context.width} y1={ys(100)} y2={ys(100)} stroke={ink.axis} />
        <text x={-padding.left} y="-18" class="axis-title">Index, {base.year} = 100</text>
        {#each SERIES as s (s.key)}
          <path
            d={path(s.key)}
            fill="none"
            stroke={COLOR[s.key]}
            stroke-width="2.5"
            stroke-linejoin="round"
            stroke-linecap="round"
          />
        {/each}
        <!-- The year the base year's hourly pay came back. -->
        {#if regained}
          {@const cx = xs(regained.year)}
          {@const cy = ys(value(regained, "hourly"))}
          <circle {cx} {cy} r="4" fill={COLOR.hourly} />
          <text x={cx - 8} y={cy - 6} text-anchor="end" class="mark-label" fill={ink.primary}
            >{regained.year}</text
          >
        {/if}
        {#each SERIES as s (s.key)}
          <text
            x={context.width + 8}
            y={ys(value(pay.last, s.key))}
            dy="0.32em"
            class="mark-label"
            fill={ink.primary}>{s.label}</text
          >
        {/each}
        {#if hovered}
          <line
            x1={xs(hovered.year)}
            x2={xs(hovered.year)}
            y1={0}
            y2={context.height}
            stroke={ink.primary}
            stroke-opacity="0.4"
            pointer-events="none"
          />
          {#each SERIES as s (s.key)}
            <circle
              cx={xs(hovered.year)}
              cy={ys(value(hovered, s.key))}
              r="4"
              fill={COLOR[s.key]}
              pointer-events="none"
            />
          {/each}
        {/if}
      </Svg>
      <Tooltip.Root x="data" xOffset={14} y={0} classes={ROOT}>
        {#snippet children({ data }: { data: Year })}
          <Tip
            title="{data.year}{data.omitOctober ? ' (11 months: no October survey)' : ''}"
            facts={[
              {
                label: "Weekly pay",
                value: `${value(data, "weekly").toFixed(1)} · ${formatDollars(data.weekly, false)}`,
                swatch: COLOR.weekly,
              },
              {
                label: "Hourly pay",
                value: `${value(data, "hourly").toFixed(1)} · ${formatDollars(data.hourly)}`,
                swatch: COLOR.hourly,
              },
              {
                label: "Weekly hours",
                value: `${value(data, "hours").toFixed(1)} · ${formatHours(data.hours)}`,
                swatch: COLOR.hours,
              },
            ]}
            note="Index, {base.year} = 100 · pay in 1982–84 dollars. In {data.year}'s own dollars the hour paid {formatDollars(
              data.nominal,
            )}."
          />
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
