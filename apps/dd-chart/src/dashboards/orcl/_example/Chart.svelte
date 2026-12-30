<script lang="ts">
  // Stacked columns, a quarter each: LayerChart lays the chart out, draws the axes and finds the
  // column under the pointer; the columns are plain rects on scales of the chart's own size.
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import { OUTCOMES } from "../data";
  import { formatCount, formatQuarter, formatQuarterMonths, formatShare } from "../format";
  import Key from "../Key.svelte";
  import { ROOT } from "../Tip.svelte";
  import { STACK, type Filed, type Quarter } from "./load";

  let { filed }: { filed: Filed } = $props();

  const quarters = $derived(filed.quarters.map((q) => q.quarter));
  const yTicks = $derived(scaleLinear().domain([0, filed.peak]).nice(4).ticks(4));
  const yDomain = $derived<[number, number]>([0, yTicks.at(-1) ?? filed.peak]);
  /** The same band the chart is given, so the columns stand where its axis and pointer expect them. */
  const band = () => scaleBand<number>().paddingInner(0.18).paddingOuter(0.1);
  const padding = { left: 36, right: 4, top: 28, bottom: 26 };
</script>

<Key
  label="What the return says"
  items={STACK.map((o) => ({ label: OUTCOMES[o].label, colour: OUTCOMES[o].colour }))}
/>

<div
  class="font-chart h-[320px]"
  role="img"
  aria-label="Stacked columns of returns per quarter, {formatQuarter(
    quarters[0] ?? 0,
  )} to {formatQuarter(quarters.at(-1) ?? 0)}, by what they say; the table view has every count."
>
  <Chart
    data={[...filed.quarters]}
    x="quarter"
    xScale={band()}
    y="total"
    {yDomain}
    {padding}
    tooltipContext={{ mode: "band" }}
  >
    {#snippet children({ context })}
      {@const xs = band().domain(quarters).range([0, context.width])}
      {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
      {@const hovered = filed.quarters.find((q) => q === context.tooltip.data)}
      <Svg>
        <Axis
          placement="left"
          grid
          tickMarks={false}
          ticks={yTicks}
          format={formatCount}
          classes={{ tickLabel: "tick" }}
        />
        <!-- A year under its first quarter; every other year where they would touch. -->
        <Axis
          placement="bottom"
          rule
          ticks={quarters.filter(
            (q) => q % 4 === 0 && (context.width >= 520 || Math.floor(q / 4) % 2 === 0),
          )}
          format={(q: number) => String(Math.floor(q / 4))}
          classes={{ tickLabel: "tick" }}
        />
        <text x={-padding.left} y="-14" class="axis-title">Returns</text>
        {#each filed.quarters as q (q.quarter)}
          {@const x = xs(q.quarter) ?? 0}
          {#if q.missing}
            <!-- The unpublished quarter: a hollow column as high as the mean of its neighbours. -->
            {@const guess =
              filed.quarters
                .filter((n) => Math.abs(n.quarter - q.quarter) === 1)
                .reduce((sum, n) => sum + n.total, 0) / 2}
            <rect
              {x}
              y={ys(guess)}
              width={xs.bandwidth()}
              height={context.height - ys(guess)}
              fill="none"
              stroke={ink.mixed}
              stroke-dasharray="2 2"
            />
          {:else}
            {#each STACK as outcome, i (outcome)}
              {@const below = STACK.slice(0, i).reduce((sum, o) => sum + q.counts[o], 0)}
              {#if q.counts[outcome] > 0}
                <rect
                  {x}
                  y={ys(below + q.counts[outcome])}
                  width={xs.bandwidth()}
                  height={ys(below) - ys(below + q.counts[outcome])}
                  fill={OUTCOMES[outcome].colour}
                  opacity={hovered === undefined || hovered === q ? 1 : 0.45}
                />
              {/if}
            {/each}
          {/if}
        {/each}
      </Svg>
      <Tooltip.Root classes={ROOT}>
        {#snippet children({ data }: { data: Quarter })}
          <p class="text-[13px] font-semibold">
            {formatQuarter(data.quarter)}
            <span class="font-normal text-secondary">{formatQuarterMonths(data.quarter)}</span>
          </p>
          {#if data.missing}
            <p class="max-w-52 whitespace-normal text-secondary">
              Not published: no profile shows this quarter, though returns were due.
            </p>
          {:else}
            <table class="mt-1 w-full tabular-nums">
              <tbody>
                {#each STACK.toReversed().filter((o) => data.counts[o] > 0) as outcome (outcome)}
                  <tr>
                    <td class="pr-3">
                      <span
                        class="mr-1 inline-block size-2.5 rounded-[2px]"
                        style:background-color={OUTCOMES[outcome].colour}
                      ></span>{OUTCOMES[outcome].label}
                    </td>
                    <td class="pr-2 text-right">{formatCount(data.counts[outcome])}</td>
                    <td class="text-right text-secondary"
                      >{formatShare(data.counts[outcome], data.total)}</td
                    >
                  </tr>
                {/each}
                <tr class="border-t border-hairline font-semibold">
                  <td class="pt-0.5 pr-3">Returns</td>
                  <td class="pt-0.5 pr-2 text-right">{formatCount(data.total)}</td>
                  <td></td>
                </tr>
              </tbody>
            </table>
          {/if}
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
