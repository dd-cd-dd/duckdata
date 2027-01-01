<script lang="ts">
  // Total private's production workers, three series indexed to the base year: real hourly pay,
  // weekly hours and real weekly pay, which is the product of the other two.
  import { Axis, Chart, Highlight, Spline, Svg, Tooltip } from "layerchart";
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatDollars, formatHours } from "../format";
  import Stepper from "../Stepper.svelte";
  import Tip, { ROOT } from "../Tip.svelte";
  import type { RealPay, Year } from "./model";

  let { pay }: { pay: RealPay } = $props();

  const [WEEKLY, HOURLY, HOURS] = palette.categorical;
  const SERIES = [
    {
      key: "productionRealWeekly",
      label: "Weekly pay",
      colour: WEEKLY,
      format: (v: number) => formatDollars(v, false),
    },
    {
      key: "productionRealHourly",
      label: "Hourly pay",
      colour: HOURLY,
      format: (v: number) => formatDollars(v),
    },
    { key: "productionHours", label: "Weekly hours", colour: HOURS, format: formatHours },
  ] as const;

  const index = (y: Year, key: (typeof SERIES)[number]["key"]): number =>
    (100 * y[key]) / pay.base[key];
  const facts = (y: Year) =>
    SERIES.map((s) => ({
      label: s.label,
      value: `${index(y, s.key).toFixed(1)} · ${s.format(y[s.key])}`,
      swatch: s.colour,
    }));
  const values = $derived(pay.years.flatMap((y) => SERIES.map((s) => index(y, s.key))));
  const yDomain = $derived([
    Math.floor(Math.min(...values) / 10) * 10,
    Math.ceil(Math.max(...values) / 10) * 10,
  ]);
  const xDomain = $derived([Math.min(...pay.years.map((y) => y.year)), pay.last.year]);
  const padding = { left: 36, right: 92, top: 30, bottom: 28 };
</script>

<div class="font-chart h-[340px] sm:h-[380px]">
  <Chart
    data={pay.years}
    x="year"
    y="productionRealWeekly"
    {xDomain}
    {yDomain}
    {padding}
    tooltipContext={{ mode: "bisect-x" }}
  >
    {#snippet children({ context })}
      {@const xs = scaleLinear().domain(xDomain).range([0, context.width])}
      {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
      <Svg>
        <Axis
          placement="left"
          grid
          tickMarks={false}
          ticks={5}
          format={String}
          classes={{ tickLabel: "tick" }}
        />
        <Axis
          placement="bottom"
          rule
          ticks={context.width < 520 ? 3 : 6}
          format={String}
          classes={{ tickLabel: "tick" }}
        />
        <line x1={0} x2={context.width} y1={ys(100)} y2={ys(100)} stroke={ink.axis} />
        <text x={-padding.left} y="-18" class="axis-title">Index, {pay.base.year} = 100</text>
        <Highlight lines={{ stroke: ink.mixed, class: "stroke-1 [stroke-dasharray:none]" }} />
        {#each SERIES as s (s.key)}
          {@const y = (d: Year) => index(d, s.key)}
          <Spline {y} stroke={s.colour} strokeWidth={2.5} />
          <text
            x={context.width + 8}
            y={ys(y(pay.last))}
            dy="0.32em"
            class="mark-label"
            fill={ink.primary}>{s.label}</text
          >
          <Highlight {y} points={{ r: 4, fill: s.colour }} />
        {/each}
        {#if pay.regained}
          {@const cx = xs(pay.regained.year)}
          {@const cy = ys(index(pay.regained, "productionRealHourly"))}
          <circle {cx} {cy} r="4" fill={HOURLY} />
          <text x={cx - 8} y={cy - 6} text-anchor="end" class="mark-label" fill={ink.primary}
            >{pay.regained.year}</text
          >
        {/if}
      </Svg>
      <Stepper
        items={pay.years}
        start={pay.last}
        label="Year: weekly pay, hourly pay and weekly hours against {pay.base.year}"
        describe={(y: Year) =>
          `${String(y.year)}: ${facts(y)
            .map((f) => `${f.label} ${f.value}`)
            .join(", ")}`}
      />
      <Tooltip.Root x="data" xOffset={14} y={0} classes={ROOT}>
        {#snippet children({ data }: { data: Year })}
          <Tip
            title="{data.year}{data.omitOctober ? ' (real pay: 11 months, no October CPI)' : ''}"
            facts={facts(data)}
            note="Pay in 1982–84 dollars; {formatDollars(
              data.productionHourly,
            )} an hour in {data.year} dollars."
          />
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
