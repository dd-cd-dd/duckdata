<script lang="ts">
  import { BarChart, Tooltip } from "layerchart";
  import { plotly } from "../../palette";
  import type { TopSeries } from "./data";

  let { rows, onpick }: { rows: TopSeries[]; onpick?: (id: string) => void } = $props();
</script>

<div class="h-[480px]">
  <BarChart
    data={rows}
    x="popularity"
    y="id"
    orientation="horizontal"
    xDomain={[0, 100]}
    padding={{ left: 130, bottom: 24, right: 12 }}
    props={{ bars: { fill: plotly.categorical[0] } }}
    onTooltipClick={(_, { data }: { data: TopSeries }) => onpick?.(data.id)}
  >
    {#snippet tooltip()}
      <Tooltip.Root>
        {#snippet children({ data }: { data: TopSeries })}
          <Tooltip.Header>{data.id}</Tooltip.Header>
          <div class="max-w-xs text-xs">{data.title}</div>
          <Tooltip.List>
            <Tooltip.Item label="popularity" value={data.popularity} />
          </Tooltip.List>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </BarChart>
</div>
