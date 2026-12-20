<script lang="ts">
  import { YEAR } from "../data";
  import { formatChange, formatDollars, formatJobs, formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadPremium, type Premium } from "./load";
  import Strips from "./Strips.svelte";

  const load = loadPremium();
  // The sector under the pointer or keyboard, in either chart: both mark it.
  let pointed = $state("");

  /** How far apart the sectors' occupation mixes are, against how far apart their premiums are. */
  function takeaway(p: Premium): string {
    const byMix = p.sectors.toSorted((a, b) => a.mix - b.mix);
    const byPremium = p.sectors.toSorted((a, b) => b.premium - a.premium);
    const [lo, hi] = [byMix[0], byMix.at(-1)];
    const [top, second, bottom] = [byPremium[0], byPremium[1], byPremium.at(-1)];
    if (!lo || !hi || !top || !second || !bottom) return "";
    return `What a sector's occupations earn nationally runs from ${formatDollars(lo.mix)} a job (${lo.name.toLowerCase()}) to ${formatDollars(hi.mix)} (${hi.name.toLowerCase()}), ${(hi.mix / lo.mix).toFixed(1)} times as much. What sectors pay over that for the same occupations runs only from ${formatChange(bottom.premium)} (${bottom.name.toLowerCase()}) to ${formatChange(second.premium)}, with ${top.name.toLowerCase()} alone at ${formatChange(top.premium)}.`;
  }

  /** Which sector tops the most strips: the one that pays the most for the same work. */
  function caption(p: Premium): string {
    const tops = p.jobs.map((j) => j.sectors.at(-1)?.code ?? "");
    const leader = p.sectors
      .map((s) => ({ s, n: tops.filter((c) => c === s.code).length }))
      .reduce((a, b) => (b.n > a.n ? b : a), { s: p.sectors[0], n: 0 });
    return `The rings spread far wider than the lines are long, so the occupations a sector employs explain most of how well it pays.${leader.s && leader.n > 1 ? ` ${leader.s.name} pays more than any other sector for ${String(leader.n)} of the ${String(p.jobs.length)} occupations below.` : ""} Hover a sector, or focus the chart and use the arrow keys, to find it in each occupation.`;
  }
</script>

<Frame
  title="Same job, different industry"
  deck="Each row is a sector in May {YEAR}. The open ring is what its occupations earn nationally; the dot is what the sector pays those same occupations; the line between them is its premium (green) or discount (blue) for the same work. Log scale, so equal lengths are equal percentages."
  {load}
  reading="pay by occupation in every sector"
  height="h-[1200px] md:h-[1090px]"
>
  {#snippet children(premium: Premium)}
    <p class="text-sm">{takeaway(premium)}</p>
    <Chart {premium} bind:pointed />
    <div class="pt-2">
      <h3 class="text-sm font-medium">The same occupation, sector by sector</h3>
      <p class="text-sm text-secondary">
        Each dot is one sector's median pay for the occupation, against its national median (shown
        beside the name), on the same log scale.
      </p>
    </div>
    <Strips {premium} bind:pointed />
  {/snippet}
  {#snippet notes(premium: Premium)}
    <p class="text-sm text-secondary">
      {caption(premium)}
    </p>
    <p class="text-xs text-secondary">
      Typical pay is the job-weighted geometric mean of detailed occupations' annual medians, so the
      premium is the job-weighted average ratio of a sector's median to the national median for the
      same occupation. A premium for the same occupation, not the same worker: seniority, region and
      the exact work still differ. Government excludes public schools and hospitals, which are in
      education and health care.
    </p>
    <TableView count={premium.sectors.length} noun="sectors">
      <thead>
        <tr>
          <th>Sector</th>
          <th>Jobs</th>
          <th>Occupations at national pay</th>
          <th>What it pays them</th>
          <th>Premium</th>
          <th>Jobs paid above national</th>
        </tr>
      </thead>
      <tbody>
        {#each premium.sectors as s (s.code)}
          <tr onpointerenter={() => (pointed = s.code)} onpointerleave={() => (pointed = "")}>
            <td class="whitespace-nowrap">{s.name}</td>
            <td>{formatJobs(s.jobs)}</td>
            <td>{formatDollars(s.mix)}</td>
            <td>{formatDollars(s.paid)}</td>
            <td>{formatChange(s.premium)}</td>
            <td>{formatPercent(s.above)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
