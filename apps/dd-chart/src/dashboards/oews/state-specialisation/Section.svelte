<script lang="ts">
  import { YEAR } from "../data";
  import { formatCount, formatTimes } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { DC, FLOOR, loadGrid, type Grid } from "./load";

  const load = loadGrid();

  /** The most and least unevenly spread groups, from the 50 states (DC left out). */
  function takeaway(grid: Grid): string {
    const states = grid.states.filter((s) => s.fips !== DC);
    const range = (col: number) => {
      const sorted = states.toSorted((a, b) => (a.cells[col]?.lq ?? 0) - (b.cells[col]?.lq ?? 0));
      return { low: sorted[0], high: sorted.at(-1) };
    };
    const first = grid.groups[0];
    const last = grid.groups.at(-1);
    const uneven = range(0);
    const even = range(grid.groups.length - 1);
    const lq = (s: Grid["states"][number] | undefined, col: number) =>
      formatTimes(s?.cells[col]?.lq ?? 1, 2);
    if (!first || !last || !uneven.high || !uneven.low || !even.high || !even.low) return "";
    return `${first.short} is the most unevenly spread, from ${lq(uneven.high, 0)} the national share in ${uneven.high.name} to ${lq(uneven.low, 0)} in ${uneven.low.name}; ${last.short.toLowerCase()} the most even, between ${lq(even.low, grid.groups.length - 1)} and ${lq(even.high, grid.groups.length - 1)} in every state.`;
  }
</script>

<Frame
  title="What each state does more of than the nation"
  deck="Each row is a state in May {YEAR}, each column one of the 22 major occupation groups: green where the group holds a larger share of the state's jobs than of the nation's, blue where a smaller one. Columns run from the most unevenly spread group to the most even; rows are ordered so that states with alike mixes of work sit together."
  {load}
  reading="May {YEAR} occupations by state"
  height="h-[1490px] md:h-[1420px]"
>
  {#snippet children(grid: Grid)}
    <p class="text-sm">{takeaway(grid)}</p>
    <Chart {grid} />
  {/snippet}
  {#snippet notes(grid: Grid)}
    <p class="text-sm text-secondary">
      Like states fall into blocks that read as familiar economies: crops and forests in the West,
      factories from Ohio to Mississippi, oil, gas and mines from Wyoming to West Virginia, casinos
      in Nevada, science and software around Boston, Washington and Denver. Columns fade to white on
      the right: office, sales and food work take about the same share of jobs everywhere.
    </p>
    <p class="text-xs text-secondary">
      No self-employed and no crop or livestock farms are counted, so farming is mostly farm labour
      hired through other employers. The District of Columbia, a city, is shown apart and coloured
      at the clamp (⅓× to 3×); the tooltip has its true values. Guam, Puerto Rico and the Virgin
      Islands are left out. A signature occupation needs {formatCount(FLOOR)} jobs in the state; residual
      "all other" occupations are left out.
    </p>
    <TableView count={grid.states.length} noun="states">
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
    </TableView>
  {/snippet}
</Frame>
