<script lang="ts">
  import { formatCount, formatTimes } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { FLOOR, loadGrid, type Grid } from "./load";

  const load = loadGrid();
</script>

<Frame
  title="What does each state do more of than the nation?"
  deck={(may: string) =>
    `Each occupation group's share of a state's jobs against its share of the nation's in ${may}: green is more, blue less. States with similar mixes of work sit together.`}
  {load}
  reading="occupations by state"
  height="h-[1305px] md:h-[1240px]"
  summary={(grid: Grid) => `${String(grid.states.length)} areas`}
>
  {#snippet children(grid: Grid)}
    <Chart {grid} />
  {/snippet}
  {#snippet table(grid: Grid)}
    <thead class="z-1">
      <tr class="[&_th]:align-bottom [&_th]:whitespace-normal!">
        <th class="sticky left-0 bg-surface">State</th>
        {#each grid.groups as group (group)}
          <th>{group}</th>
        {/each}
        <th class="text-left!">Most concentrated occupation with {formatCount(FLOOR)}+ jobs</th>
        <th>Its share against the nation's</th>
        <th>Its jobs</th>
      </tr>
    </thead>
    <tbody>
      {#each grid.states as s (s.name)}
        <tr>
          <td class="sticky left-0 bg-surface whitespace-nowrap">{s.name}</td>
          {#each s.cells as c, col (col)}
            <td>{c ? formatTimes(c.lq, 2) : ""}</td>
          {/each}
          <td class="text-left! whitespace-nowrap">{s.signature?.name}</td>
          <td>{s.signature && formatTimes(s.signature.lq, 2)}</td>
          <td>{s.signature && formatCount(s.signature.jobs)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
