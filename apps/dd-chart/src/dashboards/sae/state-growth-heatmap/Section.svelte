<script lang="ts">
  import { formatChange, listing } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { ENDS, HIGHEST, LOWEST, loadHeatmap, type Heatmap } from "./model";

  const [worst, best] = [formatChange(LOWEST, 0), formatChange(HIGHEST, 0)];

  /** The years every unit lost jobs, and what the latest year looked like. */
  function takeaway(heatmap: Heatmap): string {
    const all = heatmap.years.filter((y) => y.falling === y.units).map((y) => String(y.year));
    const latest = heatmap.years.at(-1);
    const everywhere =
      all.length === 0 ? "" : `Every state, DC and both territories lost jobs in ${listing(all)}. `;
    return latest === undefined
      ? everywhere
      : `${everywhere}In ${String(latest.year)} the median state grew ${formatChange(latest.median)} and ${String(latest.falling)} of ${String(latest.units)} lost jobs.`;
  }
</script>

<Section
  title="Every state, every year: job growth since 1940"
  deck="One row per state, one column per year. Colour is the change in total nonfarm jobs (annual average) from the year before: green grew, blue shrank."
  load={loadHeatmap()}
  reading="state employment"
  height="h-[700px]"
>
  {#snippet children(heatmap: Heatmap)}
    <p class="text-sm">{takeaway(heatmap)}</p>
    <Ramp low="{worst} or worse" high="{best} or better" ends={ENDS} />
    <Chart {heatmap} />
  {/snippet}
  {#snippet notes(heatmap: Heatmap)}
    <p class="text-sm text-secondary">
      Rows are ordered by how alike their histories are, not by name or region: neighbours rose and
      fell together, and gaps split them into groups. A full blue column is a national recession; a
      blue run inside one group is a regional bust, like the oil states in 1986 and 1987 or New
      England in 1990 and 1991. Colour stops changing at {worst} and {best}, so wartime booms and
      hurricane years in the Virgin Islands do not wash out the rest.
    </p>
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
