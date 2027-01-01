<script lang="ts">
  import { MONTHS, formatChange, formatPercent } from "../format";
  import Ramp from "../Ramp.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { END, TAILS, loadSeasons, type Seasons } from "./model";

  const end = formatPercent(END);
</script>

<Section
  title="Most metros have mild seasons; resort towns live by theirs"
  deck={({ firstYear, lastYear }: Seasons) =>
    `Jobs above or below their seasonally adjusted level, averaged over ${String(firstYear)} to ${String(lastYear)}. Each block is metros with similar years, named for its two biggest swings (highest month less lowest).`}
  load={loadSeasons()}
  reading="five years of metro employment"
  height="h-[1080px]"
  summary={(seasons: Seasons) => `${String(seasons.shapes.flat().length)} metros`}
>
  {#snippet children(seasons: Seasons)}
    <Ramp low="−{end} or lower" high="+{end} or higher" ends={TAILS} />
    <Chart shapes={seasons.shapes} />
  {/snippet}
  {#snippet head()}
    <th class={TABLE.th}>Metro</th>
    <th class={TABLE.thNum}>Swing</th>
    {#each MONTHS as month (month)}
      <th class={TABLE.thNum}>{month.slice(0, 3)}</th>
    {/each}
  {/snippet}
  {#snippet rows(seasons: Seasons)}
    {#each seasons.shapes.flat() as m (m.code)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}>{m.name}</td>
        <td class={TABLE.num}>{formatPercent(m.swing)}</td>
        {#each m.months as v, i (i)}
          <td class={TABLE.num}>{formatChange(v)}</td>
        {/each}
      </tr>
    {/each}
  {/snippet}
</Section>
