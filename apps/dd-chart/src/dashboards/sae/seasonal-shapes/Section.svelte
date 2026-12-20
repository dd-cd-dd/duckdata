<script lang="ts">
  import { MONTHS, formatChange, formatPercent } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE, TAILS } from "../ui";
  import Chart from "./Chart.svelte";
  import { END, FIRST_YEAR, LAST_YEAR, loadSeasons, type Seasons } from "./model";

  const end = formatPercent(END);

  /** The typical swing, and the biggest. */
  function takeaway(seasons: Seasons): string {
    const top = seasons.metros.toSorted((a, b) => b.swing - a.swing)[0];
    return top === undefined
      ? ""
      : `In the median metro the busiest month has ${formatPercent(seasons.median)} more jobs, relative to trend, than the quietest; in ${top.name} it is ${formatPercent(top.swing)}.`;
  }
</script>

<Section
  title="The shape of the year: seasonal patterns of every metro"
  deck="One row per metro, one column per month. Colour is how far unadjusted total nonfarm jobs sit above (green) or below (blue) BLS's seasonally adjusted figure, averaged over {FIRST_YEAR} to {LAST_YEAR}: what seasonal adjustment takes out of each month. The grey bars are each metro's swing, its highest month less its lowest."
  load={loadSeasons()}
  reading="five years of metro employment"
  height="h-[1000px]"
>
  {#snippet children(seasons: Seasons)}
    <p class="text-sm">{takeaway(seasons)}</p>
    <Ramp low="−{end} or lower" high="+{end} or higher, against the adjusted level" ends={TAILS} />
    <Chart {seasons} />
  {/snippet}
  {#snippet notes(seasons: Seasons)}
    <p class="text-sm text-secondary">
      Metros are grouped by how alike their years are, not by name or place, and run from
      summer-heavy at the top to summer-light at the bottom: summer-tourism places from Cape Cod to
      Alaska; a milder summer bulge across much of the North; the commonest shape, a January low and
      a pre-Christmas high; two groups whose jobs dip in July with the school year, deepest in
      college towns; and the winter-sun places of Florida and Arizona. Within a group the biggest
      swing comes first. Colour stops changing at ±{end}, so the resorts do not wash out everyone
      else.
    </p>
    <TableView summary="{seasons.metros.length} metros">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Metro</th>
          <th class={TABLE.thNum}>Swing</th>
          {#each MONTHS as month (month)}
            <th class={TABLE.thNum}>{month.slice(0, 3)}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each seasons.metros as m (m.code)}
          <tr class={TABLE.row}>
            <td class="{TABLE.td} whitespace-nowrap">{m.name}</td>
            <td class={TABLE.num}>{formatPercent(m.swing)}</td>
            {#each m.months as v, i (i)}
              <td class={TABLE.num}>{formatChange(v)}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
