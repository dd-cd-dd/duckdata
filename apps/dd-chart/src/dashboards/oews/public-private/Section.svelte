<script lang="ts">
  import Choice from "../Choice.svelte";
  import { YEAR } from "../data";
  import { formatChange, formatDollars, formatJobs } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { SIDES, loadSectors, type Sector, type Side } from "./load";

  const load = loadSectors();
  let side = $state<Side>("government");

  const WHO: Readonly<Record<Side, string>> = {
    government: "government",
    federal: "federal government",
    state: "state government",
    local: "local government",
  };
</script>

<Frame
  title="Government's pay advantage shrinks as pay rises"
  deck="What {WHO[
    side
  ]} pays the median worker in each occupation against private employers, May {YEAR}: green is more, blue less. Dots are sized by public jobs; the black line is the typical occupation."
  {load}
  reading="public and private pay for every occupation"
  height="h-[508px] md:h-[544px]"
>
  {#snippet children(sectors: Readonly<Record<Side, Sector>>)}
    <Choice label="Public side" options={SIDES} bind:value={side} />
    <Chart {sectors} {side} who={WHO[side]} />
  {/snippet}
  {#snippet table(sectors: Readonly<Record<Side, Sector>>)}
    {@const sector = sectors[side]}
    <TableView count={sector.occupations.length} noun="occupations">
      <thead>
        <tr>
          <th>Occupation</th>
          <th>Private median</th>
          <th>Public median</th>
          <th>Gap</th>
          <th>Public jobs</th>
          <th>Private jobs</th>
        </tr>
      </thead>
      <tbody>
        {#each sector.occupations.toSorted((a, b) => b.ratio - a.ratio) as o (o.code)}
          <tr>
            <td>{o.name}</td>
            <td>{formatDollars(o.privateMedian)}</td>
            <td>{formatDollars(o.publicMedian)}</td>
            <td>{formatChange(o.ratio)}</td>
            <td>{formatJobs(o.publicJobs)}</td>
            <td>{formatJobs(o.privateJobs)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
