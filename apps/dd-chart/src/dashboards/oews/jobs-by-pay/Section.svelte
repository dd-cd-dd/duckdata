<script lang="ts">
  import { YEAR } from "../data";
  import { formatCount, formatDollars } from "../format";
  import FamilyKey from "../FamilyKey.svelte";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadPay, type Pay } from "./load";

  const load = loadPay();
</script>

<Frame
  title="Jobs pile up at the low end of the pay scale"
  deck="Jobs in May {YEAR}, by their occupation's median annual pay in $5K bands. Each block is one occupation, as long as its number of jobs."
  {load}
  reading="jobs and pay for every occupation"
  height="h-[817px] md:h-[770px]"
>
  {#snippet children(pay: Pay)}
    <FamilyKey />
    <Chart {pay} />
  {/snippet}
  {#snippet table(pay: Pay)}
    <TableView count={pay.occupations.length} noun="occupations">
      <thead>
        <tr><th>Occupation</th><th class="text-left!">Group</th><th>Jobs</th><th>Median pay</th></tr
        >
      </thead>
      <tbody>
        {#each pay.occupations as o (o.code)}
          <tr>
            <td>{o.name}</td>
            <td class="text-left! whitespace-nowrap text-secondary">{o.family.label}</td>
            <td>{formatCount(o.jobs)}</td>
            <td>{formatDollars(o.median)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
