<script lang="ts">
  import { formatCount, formatTimes } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { loadGrid, type Grid } from "./load";

  const load = loadGrid();
</script>

<Frame
  title="What does each state do more of than the nation?"
  deck={(may: string) =>
    `Each occupation group's share of a state's jobs against its share of the nation's in ${may}: green is more, blue less. States with alike mixes of work sit together.`}
  {load}
  reading="occupations by state"
  height="h-[1305px] md:h-[1240px]"
  summary={(grid: Grid) => `${String(grid.states.length)} states`}
>
  {#snippet children(grid: Grid)}
    <Chart {grid} />
  {/snippet}
  {#snippet table(grid: Grid)}
    <thead>
      <tr>
        <th>State</th>
        <th class="text-left!">Most over-represented group</th>
        <th class="text-left!">Most under-represented group</th>
        <th class="text-left!">Signature occupation</th>
        <th>Jobs</th>
      </tr>
    </thead>
    <tbody>
      {#each grid.states as s (s.fips)}
        {@const ranked = s.cells
          .map((c, i) => ({ lq: c.lq, group: grid.groups[i]?.short ?? "" }))
          .toSorted((a, b) => b.lq - a.lq)}
        {@const hi = ranked[0]}
        {@const lo = ranked.at(-1)}
        <tr>
          <td class="whitespace-nowrap">{s.name}</td>
          <td class="text-left!">{hi ? `${hi.group} ${formatTimes(hi.lq, 2)}` : ""}</td>
          <td class="text-left!">{lo ? `${lo.group} ${formatTimes(lo.lq, 2)}` : ""}</td>
          <td class="text-left!"
            >{s.signature ? `${s.signature.name} ${formatTimes(s.signature.lq, 2)}` : ""}</td
          >
          <td>{s.signature ? formatCount(s.signature.jobs) : ""}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
