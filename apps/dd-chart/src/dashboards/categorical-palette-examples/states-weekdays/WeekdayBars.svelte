<script lang="ts">
  import { scaleOrdinal } from "d3-scale";
  import { BarChart, Tooltip } from "layerchart";
  import { palette } from "../../palette/palette.svelte";
  import { TIP } from "../../palette/tooltip";
  import { WEEKDAYS, type Weekday } from "./load";

  let { weekdays }: { weekdays: readonly Weekday[] } = $props();

  const count = new Intl.NumberFormat("en-US");
  const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
</script>

<div
  class="font-chart h-[340px]"
  role="img"
  aria-label="Bar chart of FRED series by the weekday of their last update: {weekdays
    .map((w) => `${w.day} ${count.format(w.series)}`)
    .join(', ')}"
>
  <BarChart
    data={weekdays}
    x="day"
    y="series"
    c="day"
    cScale={scaleOrdinal()}
    cDomain={[...WEEKDAYS]}
    cRange={[...palette.colors]}
    bandPadding={0.2}
    padding={{ left: 44, right: 4, top: 20, bottom: 24 }}
    labels={{ format: (n: number) => compact.format(n) }}
    props={{
      bars: { strokeWidth: 0 },
      yAxis: { format: (n: number) => compact.format(n), ticks: 5 },
    }}
  >
    {#snippet tooltip()}
      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Weekday })}
          <Tooltip.Header>{data.day}</Tooltip.Header>
          <Tooltip.List>
            <Tooltip.Item
              label="Series"
              value={count.format(data.series)}
              color={palette.colors[WEEKDAYS.indexOf(data.day)] ?? palette.ink}
            />
          </Tooltip.List>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </BarChart>
</div>
