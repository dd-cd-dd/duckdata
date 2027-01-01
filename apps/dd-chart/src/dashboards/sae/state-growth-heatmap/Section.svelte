<script lang="ts">
  import { formatChange } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { CLEAR, ENDS, loadHeatmap, type Heatmap } from "./model";
</script>

<Section
  title="In 2009 and 2020 every state lost jobs"
  deck={({ years }: Heatmap) =>
    `Annual-average nonfarm jobs, change on the year before, ${String(years[0]?.year)} to ${String(years.at(-1)?.year)}. DC, Puerto Rico and the Virgin Islands count as states. Rows that rose and fell together sit together.`}
  load={loadHeatmap()}
  reading="state employment"
  height="h-[880px] lg:h-[820px]"
  summary={(heatmap: Heatmap) => `${String(heatmap.years.length)} years`}
>
  {#snippet children(heatmap: Heatmap)}
    <Ramp
      low="{formatChange(CLEAR * ENDS[0], 0)} or worse"
      high="{formatChange(CLEAR * ENDS[1], 0)} or better"
      ends={ENDS}
    />
    <Chart {heatmap} />
  {/snippet}
  {#snippet head()}
    <th class={TABLE.th}>Year</th>
    <th class={TABLE.thNum}>Median state</th>
    <th class={TABLE.thNum}>Losing jobs</th>
    <th class={TABLE.th}>Fastest</th>
    <th class={TABLE.th}>Slowest</th>
  {/snippet}
  {#snippet rows(heatmap: Heatmap)}
    {#each heatmap.years.toReversed() as { year, ranked, median, falling } (year)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}>{year}</td>
        <td class={TABLE.num}>{formatChange(median)}</td>
        <td class={TABLE.num}>{falling} of {ranked.length}</td>
        {#each [...ranked.slice(0, 1), ...ranked.slice(-1)] as end, i (i)}
          <td class={TABLE.td}>{end.name} {formatChange(end.growth)}</td>
        {/each}
      </tr>
    {/each}
  {/snippet}
</Section>
