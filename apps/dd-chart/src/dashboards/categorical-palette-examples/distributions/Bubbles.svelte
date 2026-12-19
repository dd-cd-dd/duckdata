<script lang="ts">
  import { scalePoint, scaleSqrt } from "d3-scale";
  import { Axis, Chart, Circle, Svg, Tooltip } from "layerchart";
  import { palette } from "../../palette/palette.svelte";
  import { TIP } from "../../palette/tooltip";
  import type { Buyers } from "./data";

  let { buyers, height }: { buyers: readonly Buyers[]; height: number } = $props();

  let width = $state(0);
  // Area is loans. No two bubbles touch at any width from 288 px up: the largest radius follows the
  // width, as incomes close up with it, and stops where bubbles of neighbouring rows would meet. A
  // smallest radius would break that.
  const radius = $derived(
    scaleSqrt()
      .domain([0, Math.max(...buyers.map((b) => b.loans))])
      .range([0, Math.min(40, width / 25)]),
  );
  const dollars = (v: number) => `$${String(v / 1000)}k`;
</script>

<div class="font-chart" style:height="{height}px" bind:clientWidth={width}>
  <Chart
    data={[...buyers]}
    x="income"
    xDomain={[62_000, 128_000]}
    y="age"
    yScale={scalePoint().padding(0.5)}
    padding={{ left: 60, right: 8, top: 8, bottom: 40 }}
    tooltipContext={{ mode: "quadtree", radius: 40 }}
  >
    {#snippet children({ context })}
      {@const hovered = buyers.find((b) => b === context.tooltip.data)}
      <Svg>
        <Axis placement="left" grid />
        <Axis placement="bottom" grid rule ticks={6} format={dollars} label="Median income" />
        <!-- Hovered, the outline thickens outwards only: inwards it would fill the smallest bubbles. -->
        {#each buyers as b (b.age + b.sex)}
          <Circle
            cx={context.xScale(b.income)}
            cy={context.yScale(b.age)}
            r={radius(b.loans) + (b === hovered ? 0.875 : 0)}
            fill={palette.colors[b.slot]}
            stroke={palette.ink}
            strokeWidth={b === hovered ? 2.5 : 0.75}
          />
        {/each}
      </Svg>
      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Buyers })}
          <Tooltip.Header color={palette.colors[data.slot]}>{data.sex}, {data.age}</Tooltip.Header>
          <Tooltip.List>
            <Tooltip.Item label="Median income" value={dollars(data.income)} valueAlign="right" />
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
