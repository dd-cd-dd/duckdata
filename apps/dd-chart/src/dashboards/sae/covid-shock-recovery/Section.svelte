<script lang="ts">
  import { formatChange, formatCount, formatMonth } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadShock, type Shock } from "./model";
</script>

<Section
  title="Many metros still have fewer jobs than before the pandemic"
  deck="Each dot is a US metro, as large as its jobs in February 2020: its jobs now against then, by how far it fell that spring and by how fast it had grown before. Seasonally adjusted."
  load={loadShock()}
  reading="metro jobs"
  height="h-[460px]"
>
  {#snippet children(data: Shock)}
    <Chart {data} />
  {/snippet}
  {#snippet table(data: Shock)}
    <TableView summary="{data.metros.length} metros">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Metro</th>
          <th class={TABLE.thNum}>Jobs, Feb 2020</th>
          <th class={TABLE.thNum}>Feb to Apr 2020</th>
          <th class={TABLE.thNum}>Feb 2020 to {formatMonth(data.latest)}</th>
          <th class={TABLE.thNum}>Feb 2015 to Feb 2020</th>
        </tr>
      </thead>
      <tbody>
        {#each data.metros as m (m.code)}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{m.name}</td>
            <td class={TABLE.num}>{formatCount(m.jobs)}</td>
            <td class={TABLE.num}>{formatChange(m.fall)}</td>
            <td class={TABLE.num}>{formatChange(m.since)}</td>
            <td class={TABLE.num}>{formatChange(m.before)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
