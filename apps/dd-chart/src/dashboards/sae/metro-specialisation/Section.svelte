<script lang="ts">
  import { formatCount, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadSpecialisation, type Specialisation } from "./model";

  const load = loadSpecialisation();
  let year = $state("the latest year");
  load.then(
    (d) => (year = String(d.year)),
    () => undefined,
  );
</script>

<Section
  title="Some metros lean heavily on one industry"
  deck="Each dot is a metro, by the industry group's share of its jobs in {year}, on a log scale. The vertical line is the median metro and the grey band spans the 50 states."
  {load}
  reading="metro and state employment"
  height="h-[1160px]"
>
  {#snippet children(data: Specialisation)}
    <Chart {data} />
  {/snippet}
  {#snippet table(data: Specialisation)}
    <TableView summary="{data.metros.length} metros">
      <thead class={TABLE.head}>
        <tr>
          <th class={TABLE.th}>Metro</th>
          <th class={TABLE.thNum}>Jobs</th>
          {#each data.strips as s (s.sector)}
            <th class={TABLE.thNum}>{s.label}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each data.metros as m (m.code)}
          <tr class={TABLE.row}>
            <td class="{TABLE.td} whitespace-nowrap">{m.name}</td>
            <td class={TABLE.num}>{formatCount(m.total)}</td>
            {#each data.strips as s (s.sector)}
              {@const share = m.shares.get(s.sector)}
              <td class={TABLE.num}>{share === undefined ? "" : formatPercent(share)}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Section>
