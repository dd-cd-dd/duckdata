<script lang="ts">
  import { scaleSqrt } from "d3-scale";
  import { Axis, Chart, Circle, Svg, Text, Tooltip } from "layerchart";
  import { palette } from "../palette.svelte";
  import type { Buyers } from "./data";

  let { buyers, height }: { buyers: readonly Buyers[]; height: number } = $props();

  let width = $state(0);
  // Area is loans.
  const radius = $derived(
    scaleSqrt()
      .domain([0, Math.max(...buyers.map((b) => b.loans))])
      .range([0, Math.max(18, Math.min(36, width / 28))]),
  );
  /** The bubbles that can hold their state's name, less those whose name would touch a larger one's. */
  function named(x: (income: number) => number, y: (value: number) => number): Buyers[] {
    const kept: Buyers[] = [];
    for (const b of buyers) {
      const touches = (other: Buyers) =>
        Math.abs(x(other.income) - x(b.income)) < 20 && Math.abs(y(other.value) - y(b.value)) < 13;
      if (radius(b.loans) >= 11 && !kept.some(touches)) kept.push(b);
    }
    return kept;
  }
  const dollars = (v: number) => `$${String(v / 1000)}k`;
</script>

<div style:height="{height}px" bind:clientWidth={width}>
  <Chart
    data={[...buyers]}
    x="income"
    y="value"
    xDomain={[50_000, 175_000]}
    yDomain={[150_000, 750_000]}
    padding={{ left: 60, right: 8, top: 8, bottom: 40 }}
    tooltipContext={{ mode: "quadtree", radius: 40 }}
  >
    {#snippet children({ context })}
      {@const hovered = buyers.find((b) => b === context.tooltip.data)}
      <Svg>
        <Axis placement="left" grid ticks={6} format={dollars} label="Median home value" />
        <Axis placement="bottom" grid rule ticks={6} format={dollars} label="Median income" />
        {#each buyers as b (b.state + b.sex)}
          <Circle
            cx={context.xScale(b.income)}
            cy={context.yScale(b.value)}
            r={radius(b.loans)}
            fill={palette.colors[b.slot]}
            fillOpacity={0.85}
            stroke={palette.ink}
            strokeWidth={b === hovered ? 2.5 : 0.75}
          />
        {/each}
        {#each named( (v) => Number(context.xScale(v)), (v) => Number(context.yScale(v)) ) as b (b.state + b.sex)}
          <Text
            x={context.xScale(b.income)}
            y={context.yScale(b.value)}
            value={b.state}
            textAnchor="middle"
            verticalAnchor="middle"
            fill={palette.ink}
            class="pointer-events-none text-[11px]"
          />
        {/each}
      </Svg>
      <Tooltip.Root>
        {#snippet children({ data }: { data: Buyers })}
          <Tooltip.Header color={palette.colors[data.slot]}>{data.sex}, {data.state}</Tooltip.Header
          >
          <Tooltip.List>
            <Tooltip.Item label="Median income" value={dollars(data.income)} valueAlign="right" />
            <Tooltip.Item
              label="Median home value"
              value={dollars(data.value)}
              valueAlign="right"
            />
            <Tooltip.Item
              label="Loans"
              value={data.loans.toLocaleString("en-US")}
              valueAlign="right"
            />
          </Tooltip.List>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
