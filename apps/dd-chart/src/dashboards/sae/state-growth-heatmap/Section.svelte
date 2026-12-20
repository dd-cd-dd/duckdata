<script lang="ts">
  import { formatChange } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { ENDS, HIGHEST, LOWEST, loadHeatmap, type Heatmap } from "./model";

  const [worst, best] = [formatChange(LOWEST, 0), formatChange(HIGHEST, 0)];
</script>

<Section
  title="In 2009 and 2020 every state lost jobs"
  deck="Change in nonfarm jobs from the year before, by annual average. States whose jobs rose and fell together sit together."
  load={loadHeatmap()}
  reading="state employment"
  height="h-[740px]"
>
  {#snippet children(heatmap: Heatmap)}
    <Ramp low="{worst} or worse" high="{best} or better" ends={ENDS} />
    <Chart {heatmap} />
  {/snippet}
  {#snippet table(heatmap: Heatmap)}
    <TableView summary="{heatmap.years.length} years">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Year</th>
          <th class={TABLE.thNum}>Median state</th>
          <th class={TABLE.thNum}>Losing jobs</th>
          <th class={TABLE.th}>Fastest</th>
          <th class={TABLE.th}>Slowest</th>
        </tr>
      </thead>
      <tbody>
        {#each heatmap.years.toReversed() as y (y.year)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{y.year}</td>
            <td class={TABLE.num}>{formatChange(y.median)}</td>
            <td class={TABLE.num}>{y.falling} of {y.units}</td>
            <td class={TABLE.td}>{y.fastest.name} {formatChange(y.fastest.growth)}</td>
            <td class={TABLE.td}>{y.slowest.name} {formatChange(y.slowest.growth)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
