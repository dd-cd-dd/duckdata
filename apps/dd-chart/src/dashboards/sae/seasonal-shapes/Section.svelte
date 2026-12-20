<script lang="ts">
  import { MONTHS, formatChange, formatPercent } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE, TAILS } from "../ui";
  import Chart from "./Chart.svelte";
  import { END, FIRST_YEAR, LAST_YEAR, loadSeasons, type Seasons } from "./model";

  const end = formatPercent(END);
</script>

<Section
  title="Most metros have mild seasons; resort towns live by theirs"
  deck="How far each metro's jobs run above or below their seasonally adjusted level, averaged over {FIRST_YEAR} to {LAST_YEAR}. Metros with alike years sit together; grey bars are the highest month less the lowest."
  load={loadSeasons()}
  reading="five years of metro employment"
  height="h-[980px]"
>
  {#snippet children(seasons: Seasons)}
    <Ramp low="−{end} or lower" high="+{end} or higher" ends={TAILS} />
    <Chart {seasons} />
  {/snippet}
  {#snippet table(seasons: Seasons)}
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
