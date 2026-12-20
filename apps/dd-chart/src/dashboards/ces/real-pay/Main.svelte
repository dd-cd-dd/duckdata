<script lang="ts">
  // Total private's production workers, three series indexed to the peak year: real hourly pay,
  // weekly hours and real weekly pay, which is the product of the other two.
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatChange, formatDollars, formatHours } from "../format";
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
    Math.floor(Math.min(...values) / 5) * 5 - 2,
    Math.ceil(Math.max(...values) / 5) * 5,
  ]);
  const xDomain = $derived<[number, number]>([pay.first.year, pay.last.year]);
  const yTicks = $derived(
    Array.from(
      { length: Math.floor((yDomain[1] - yDomain[0]) / 5) + 1 },
      (_, i) => Math.ceil(yDomain[0] / 5) * 5 + 5 * i,
    ).filter((t) => t <= yDomain[1]),
  );
  const padding = { left: 36, right: 128, top: 24, bottom: 28 };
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
      {@const trough = pay.trough}
      {@const regained = pay.regained}
      <Svg>
        <Axis placement="left" grid ticks={yTicks} format={(t: number) => String(t)} />
        <Axis
          placement="bottom"
          rule
          ticks={context.width < 520 ? 5 : 10}
          format={(t: number) => String(t)}
        />
        <line x1={0} x2={context.width} y1={ys(100)} y2={ys(100)} stroke={ink.axis} />
        <line
          x1={xs(base.year)}
          x2={xs(base.year)}
          y1={-8}
          y2={context.height}
          stroke={ink.secondary}
          stroke-dasharray="3 3"
        />
        <text x={xs(base.year) + 4} y={-12} dy="0.7em" font-size="12" fill={ink.secondary}
          >{base.year} = 100</text
        >
        <!-- Edged in ink, as the colours are faint on the page. -->
        {#each SERIES as s (s.key)}
          <path
            d={path(s.key)}
            fill="none"
            stroke={ink.primary}
            stroke-width="4"
            stroke-linejoin="round"
            stroke-linecap="round"
          />
          <path
            d={path(s.key)}
            fill="none"
            stroke={COLOR[s.key]}
            stroke-width="2.5"
            stroke-linejoin="round"
            stroke-linecap="round"
          />
        {/each}
        <!-- The trough and the year the base year's hourly pay came back. -->
        {#each [trough, ...(regained ? [regained] : [])] as mark, i (mark.year)}
          {@const cx = xs(mark.year)}
          {@const cy = ys(value(mark, "hourly"))}
          <circle {cx} {cy} r="4" fill={COLOR.hourly} stroke={ink.primary} />
          <text
            x={i === 0 ? cx : cx - 8}
            y={i === 0 ? cy + 16 : cy - 8}
            dy={i === 0 ? "0.7em" : "0"}
            text-anchor={i === 0 ? "middle" : "end"}
            font-size="12"
            fill={ink.primary}
            paint-order="stroke"
            stroke={ink.surface}
            stroke-width="3"
            stroke-linejoin="round"
            >{i === 0
              ? `${String(mark.year)}: hourly pay ${formatChange(mark.hourly / base.hourly - 1, 0)}`
              : `${String(mark.year)}: back above ${String(base.year)}`}</text
          >
        {/each}
        {#each SERIES as s (s.key)}
          {@const end = pay.last}
          <text
            x={context.width + 8}
            y={ys(value(end, s.key))}
            dy="0.32em"
            font-size="12"
            fill={ink.primary}
          >
            <tspan font-weight="600">{s.label}</tspan>
            <tspan fill={ink.secondary}> {formatChange(end[s.key] / base[s.key] - 1, 0)}</tspan>
          </text>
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
              stroke={ink.primary}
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
