<script lang="ts">
  import { MONTHS, formatChange, formatPercent } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { END, FIRST_YEAR, LAST_YEAR, TAILS, loadSeasons, type Seasons } from "./model";

  const end = formatPercent(END);
</script>

<Section
  title="Most metros have mild seasons; resort towns live by theirs"
  deck={() =>
    `How far each metro's jobs run above or below their seasonally adjusted level, averaged over ${String(FIRST_YEAR)} to ${String(LAST_YEAR)}. Metros with alike years sit together; grey bars are the highest month less the lowest.`}
  load={loadSeasons()}
  reading="five years of metro employment"
  height="h-[980px]"
  summary={(seasons: Seasons) => `${String(seasons.metros.length)} metros`}
>
  {#snippet children(seasons: Seasons)}
    <Ramp low="−{end} or lower" high="+{end} or higher" ends={TAILS} />
    <Chart {seasons} />
  {/snippet}
  {#snippet head()}
    <th class={TABLE.th}>Metro</th>
    <th class={TABLE.thNum}>Swing</th>
    {#each MONTHS as month (month)}
      <th class={TABLE.thNum}>{month.slice(0, 3)}</th>
    {/each}
  {/snippet}
  {#snippet rows(seasons: Seasons)}
    {#each seasons.metros as m (m.code)}
      <tr class={TABLE.row}>
        <td class="{TABLE.td} whitespace-nowrap">{m.name}</td>
        <td class={TABLE.num}>{formatPercent(m.swing)}</td>
        {#each m.months as v, i (i)}
          <td class={TABLE.num}>{formatChange(v)}</td>
        {/each}
      </tr>
    {/each}
  {/snippet}
</Section>
