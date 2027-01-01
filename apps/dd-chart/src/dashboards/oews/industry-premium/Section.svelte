<script lang="ts">
  import { formatChange, formatDollars, formatJobs, formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { loadPremium, type Premium } from "./load";
  import Strips from "./Strips.svelte";

  const load = loadPremium();
  // The sector under the pointer or keyboard, in either chart: both mark it.
  let pointed = $state("");
</script>

<Frame
  title="Industries pay differently mostly because they employ different occupations"
  deck={(may: string) =>
    `Typical annual pay by sector in ${may}, a job-weighted average of occupation medians: what its occupations earn nationally (ring) and what the sector pays them (dot). Green is a premium, blue a discount.`}
  {load}
  reading="pay by occupation in every sector"
  height="h-[1028px] md:h-[988px]"
  summary={(premium: Premium) => `${String(premium.sectors.length)} sectors`}
>
  {#snippet children(premium: Premium)}
    <Chart {premium} bind:pointed />
    <div class="pt-2">
      <h3 class="text-sm font-medium">The same occupation, sector by sector</h3>
      <p class="text-sm text-secondary">
        Each dot is one sector's median pay for the occupation, against its national median (beside
        the name).
      </p>
    </div>
    <Strips {premium} bind:pointed />
  {/snippet}
  {#snippet table(premium: Premium)}
    <thead>
      <tr>
        <th>Sector</th>
        <th>Jobs</th>
        <th>Occupations at national pay</th>
        <th>What it pays them</th>
        <th>Premium</th>
        <th>Jobs in occupations paid above national</th>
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
  {/snippet}
</Frame>
