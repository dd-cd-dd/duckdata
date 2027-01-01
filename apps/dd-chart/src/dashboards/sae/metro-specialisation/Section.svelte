<script lang="ts">
  import { formatCount, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadSpecialisation, type Specialisation } from "./model";
</script>

<Section
  title="Some metros lean heavily on one industry"
  deck={(data: Specialisation) =>
    `Each dot is a metro: the industry group's share of its jobs in ${String(data.year)}, on a log scale. The heavy line is the median metro; the grey band runs from the lowest to the highest state.`}
  load={loadSpecialisation()}
  reading="metro and state employment"
  height="h-[1710px] sm:h-[1260px] lg:h-[1135px]"
  summary={(data: Specialisation) => `${String(data.metros.length)} metros`}
>
  {#snippet children(data: Specialisation)}
    <Chart {data} />
  {/snippet}
  {#snippet head(data: Specialisation)}
    <th class={TABLE.th}>Metro</th>
    <th class={TABLE.thNum}>Jobs</th>
    {#each data.strips as s (s.sector)}
      <th class={TABLE.thNum}>{s.label}</th>
    {/each}
  {/snippet}
  {#snippet rows(data: Specialisation)}
    {#each data.metros as m (m.code)}
      <tr class={TABLE.row}>
        <td class={TABLE.td}>{m.name}</td>
        <td class={TABLE.num}>{formatCount(m.total)}</td>
        {#each data.strips as s (s.sector)}
          {@const share = m.shares.get(s.sector)}
          <td class={TABLE.num}>{share === undefined ? "" : formatPercent(share)}</td>
        {/each}
      </tr>
    {/each}
  {/snippet}
</Section>
