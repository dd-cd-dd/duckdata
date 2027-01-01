<script lang="ts">
  // Each private supersector's real weekly pay in the base year and the last, with dot area its share
  // of production jobs: most sectors move right while the jobs move to the low-paid left, so the
  // total, the last row, moves left.
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { scaleBand, scaleLinear, scaleSqrt } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatDollars } from "../format";
  import Stepper from "../Stepper.svelte";
  import Tip, { ROOT } from "../Tip.svelte";
  import type { Move, RealPay } from "./model";

  let { pay }: { pay: RealPay } = $props();

  const pays = $derived(pay.moves.flatMap((m) => m.weekly));
  const x = $derived(
    scaleLinear()
      .domain([Math.min(...pays), Math.max(...pays)])
      .nice(),
  );
  let width = $state(0);
  // The names sit left of the plot on a wide screen and above each row on a narrow one.
  const wide = $derived(width >= 640);
  const ROW = $derived(wide ? 34 : 48);
  const padding = $derived({ left: wide ? 176 : 8, right: 16, top: 8, bottom: 46 });
  const height = $derived(pay.moves.length * ROW + padding.top + padding.bottom);
  // Area is share of jobs: a sector with every job would be a 28px dot.
  const radius = scaleSqrt().range([0, 28]);
</script>

<div class="font-chart" bind:clientWidth={width} style:height="{height}px">
  {#if width > 0}
    <Chart
      data={pay.moves}
      x={(m: Move) => m.weekly[1]}
      y="code"
      yScale={scaleBand()}
      yDomain={pay.moves.map((m) => m.code)}
      xDomain={x.domain()}
      {padding}
      tooltipContext={{ mode: "band" }}
    >
      {#snippet children({ context })}
        {@const xs = x.copy().range([0, context.width])}
        <Svg>
          <Axis
            placement="bottom"
            grid
            tickMarks={false}
            ticks={wide ? 10 : 5}
            format={(v: number) => formatDollars(v, false)}
            classes={{ tickLabel: "tick" }}
          />
          <text
            x={context.width / 2}
            y={context.height + 40}
            text-anchor="middle"
            class="axis-title">Real weekly pay, 1982–84 dollars</text
          >
          {#each pay.moves as m, i (m.code)}
            {@const cy = i * ROW + (wide ? ROW / 2 : 33)}
            {@const x0 = xs(m.weekly[0])}
            {@const x1 = xs(m.weekly[1])}
            {@const r0 = m.total ? 4 : Math.max(2.5, radius(m.shares[0]))}
            {@const r1 = m.total ? 4 : Math.max(2.5, radius(m.shares[1]))}
            {@const way = Math.sign(x1 - x0)}
            {#if m.total}
              <line
                x1={-padding.left}
                x2={context.width}
                y1={i * ROW}
                y2={i * ROW}
                stroke={ink.axis}
              />
            {/if}
            {#if context.tooltip.data === m}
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
              y={wide ? cy : i * ROW + 12}
              dy="0.32em"
              text-anchor={wide ? "end" : "start"}
              class="mark-label"
              font-weight={m.total ? 600 : 400}
              fill={ink.primary}>{m.name}</text
            >
            {#if Math.abs(x1 - x0) > r0 + r1 + 6}
              <line
                x1={x0 + way * (r0 + 2)}
                x2={x1 - way * (r1 + 5)}
                y1={cy}
                y2={cy}
                stroke={ink.mixed}
                stroke-width="1.5"
              />
              <path d="M{x1 - way * (r1 + 2)},{cy}l{-6 * way},-3.5v7z" fill={ink.mixed} />
            {/if}
            <circle cx={x0} {cy} r={r0} fill={ink.hollow} stroke={ink.primary} />
            <circle cx={x1} {cy} r={r1} fill={palette.categorical[0]} />
          {/each}
        </Svg>
        <Stepper
          items={pay.moves}
          rows
          label="Supersector: real weekly pay, {pay.base.year} to {pay.last.year}"
          describe={(m: Move) =>
            `${m.name}: ${m.facts.map((f) => `${f.label} ${f.value}`).join(", ")}`}
        />
        <Tooltip.Root x="pointer" y="pointer" xOffset={14} yOffset={14} classes={ROOT}>
          {#snippet children({ data }: { data: Move })}
            <Tip
              title={data.name}
              sub="{pay.base.year} → {pay.last.year}"
              facts={data.facts}
              note="Pay in 1982–84 dollars."
            />
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  {/if}
</div>
