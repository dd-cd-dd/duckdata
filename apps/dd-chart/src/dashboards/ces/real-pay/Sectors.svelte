<script lang="ts">
  // Each private supersector's real weekly pay in the base year and the last, on total private's
  // base-year week = 100, with dot area its share of production jobs: most sectors move right while
  // the jobs move to the low-paid left, so the total, the last row, moves left.
  import { Chart, Svg, Tooltip } from "layerchart";
  import { scaleBand, scaleLinear, scaleSqrt } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatChange, formatDollars, formatHours } from "../format";
  import Tip, { ROOT } from "../Tip.svelte";
  import { at, formatShare, index, type RealPay, type Year } from "./model";

  let { pay }: { pay: RealPay } = $props();

  interface Row {
    readonly code: string;
    readonly name: string;
    readonly from: Year;
    readonly to: Year;
    /** Share of total private's production jobs, base year and last year; 1 for the total. */
    readonly shareFrom: number;
    readonly shareTo: number;
    readonly total: boolean;
  }

  const base = $derived(pay.base);
  const rows = $derived(
    [...pay.sectors, pay.total].flatMap((s): Row[] => {
      const from = at(s, base.year);
      const to = at(s, pay.last.year);
      return from === undefined || to === undefined
        ? []
        : [
            {
              code: s.code,
              name: s.name,
              from,
              to,
              shareFrom: from.jobs / base.jobs,
              shareTo: to.jobs / pay.last.jobs,
              total: s === pay.total,
            },
          ];
    }),
  );
  const level = (y: Year): number => index(y.weekly, base.weekly);
  const xDomain = $derived.by((): [number, number] => {
    const all = rows.flatMap((r) => [level(r.from), level(r.to)]);
    return [Math.floor(Math.min(...all) / 10) * 10 - 10, Math.ceil(Math.max(...all) / 10) * 10];
  });
  let width = $state(0);
  // The names sit left of the plot on a wide screen and above each row on a narrow one.
  const wide = $derived(width >= 640);
  const ROW = $derived(wide ? 34 : 48);
  const padding = $derived({ left: wide ? 176 : 8, right: 40, top: 8, bottom: 30 });
  const height = $derived(rows.length * ROW + padding.top + padding.bottom);
  const ticks = $derived(
    Array.from({ length: Math.floor((xDomain[1] - xDomain[0]) / 25) + 1 }, (_, i) => {
      return Math.ceil(xDomain[0] / 25) * 25 + 25 * i;
    }).filter((t) => t <= xDomain[1]),
  );
  // Area is share of jobs: a sector with every job would be a 28px dot.
  const radius = scaleSqrt().domain([0, 1]).range([0, 28]);
  const BLUE = palette.categorical[0];
</script>

<div class="font-chart" bind:clientWidth={width} style:height="{height}px">
  {#if width > 0}
    <Chart
      data={[...rows]}
      y="code"
      yScale={scaleBand().paddingInner(0).paddingOuter(0)}
      yDomain={rows.map((r) => r.code)}
      {xDomain}
      {padding}
      tooltipContext={{ mode: "band" }}
    >
      {#snippet children({ context })}
        {@const xs = scaleLinear().domain(xDomain).range([0, context.width])}
        {@const hovered = rows.find((r) => r === context.tooltip.data)}
        <Svg>
          {#each ticks as t (t)}
            <line
              x1={xs(t)}
              x2={xs(t)}
              y1={0}
              y2={context.height}
              stroke={t === 100 ? ink.axis : ink.hairline}
            />
            <text
              x={xs(t)}
              y={context.height + 16}
              text-anchor="middle"
              font-size="11"
              fill={ink.secondary}>{t}</text
            >
          {/each}
          {#each rows as r, i (r.code)}
            {@const cy = i * ROW + (wide ? ROW / 2 : 32)}
            {@const x0 = xs(level(r.from))}
            {@const x1 = xs(level(r.to))}
            {@const r0 = r.total ? 4 : Math.max(2.5, radius(r.shareFrom))}
            {@const r1 = r.total ? 4 : Math.max(2.5, radius(r.shareTo))}
            {@const gap = Math.abs(x1 - x0) > r0 + r1 + 6}
            {#if r.total}
              <line
                x1={-padding.left}
                x2={context.width}
                y1={i * ROW}
                y2={i * ROW}
                stroke={ink.axis}
              />
            {/if}
            {#if hovered === r}
              <rect
                x={-padding.left}
                y={i * ROW}
                width={context.width + padding.left}
                height={ROW}
                fill={ink.wash}
              />
            {/if}
            <text
              x={wide ? -12 : 0}
              y={wide ? cy : i * ROW + 8}
              dy="0.32em"
              text-anchor={wide ? "end" : "start"}
              font-size="12"
              font-weight={r.total ? 600 : 400}
              fill={ink.primary}>{r.name}</text
            >
            {#if gap}
              <line
                x1={x0 + (x1 > x0 ? r0 + 2 : -r0 - 2)}
                x2={x1 + (x1 > x0 ? -r1 - 5 : r1 + 5)}
                y1={cy}
                y2={cy}
                stroke={ink.mixed}
                stroke-width="1.5"
              />
              <path
                d="M{x1 + (x1 > x0 ? -r1 - 2 : r1 + 2)},{cy}l{x1 > x0 ? -6 : 6},-3.5v7z"
                fill={ink.mixed}
              />
            {/if}
            <circle cx={x0} {cy} r={r0} fill={ink.surface} stroke={ink.mixed} stroke-width="1.5" />
            <circle
              cx={x1}
              {cy}
              r={r1}
              fill={BLUE}
              fill-opacity="0.85"
              stroke={ink.surface}
              stroke-width="1.5"
            />
            <text
              x={Math.max(x0 + r0, x1 + r1) + 6}
              y={cy}
              dy="0.32em"
              font-size="11"
              font-weight={r.total ? 600 : 400}
              fill={ink.secondary}>{formatChange(r.to.weekly / r.from.weekly - 1, 0)}</text
            >
          {/each}
        </Svg>
        <Tooltip.Root x="pointer" y="pointer" xOffset={14} yOffset={14} classes={ROOT}>
          {#snippet children({ data }: { data: Row })}
            <Tip
              title={data.name}
              facts={[
                { y: data.from, share: data.shareFrom },
                { y: data.to, share: data.shareTo },
              ].map(({ y, share }) => ({
                label: String(y.year),
                value: `${formatDollars(y.weekly, false)} a week · ${formatHours(y.hours)}${data.total ? "" : ` · ${formatShare(share)} of jobs`}`,
              }))}
              note="Real weekly pay {formatChange(
                data.to.weekly / data.from.weekly - 1,
                0,
              )}, hours {formatChange(
                data.to.hours / data.from.hours - 1,
                0,
              )}. Pay in 1982–84 dollars."
              width="w-80"
            />
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  {/if}
</div>
