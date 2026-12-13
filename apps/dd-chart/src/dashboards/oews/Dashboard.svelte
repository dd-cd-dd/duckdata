<script lang="ts">
  import { CEILING, YEAR, loadOccupations } from "./data";
  import { formatCount, formatDollars, formatJobs } from "./format";
  import GroupsOverTime from "./groups-over-time/Section.svelte";
  import IndustryPremium from "./industry-premium/Section.svelte";
  import JobsByPay from "./jobs-by-pay/Section.svelte";
  import MetroSize from "./metro-size/Section.svelte";
  import PayGrowthByLevel from "./pay-growth-by-level/Section.svelte";
  import PayRanges from "./pay-ranges/Section.svelte";
  import PublicPrivate from "./public-private/Section.svelte";
  import StaffingMatrix from "./staffing-matrix/Section.svelte";
  import StateSpecialisation from "./state-specialisation/Section.svelte";
  import StateWageFloor from "./state-wage-floor/Section.svelte";

  // The opening figures come from the read the first two charts share, so they cost nothing more.
  const occupations = loadOccupations();
</script>

<!--
  The sections run from the occupations themselves (what the jobs are, what they pay and how far
  pay spreads inside one), to fifteen years of change (jobs, then pay), to who employs them
  (industries, then public against private), to where (states, metros). The states' wage floors
  come last: they bring the page back to its main trend, the rise of pay at the bottom, and theirs
  is the one heavy read (every May of the state table), which no other chart then waits behind.
-->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Occupational Employment and Wage Statistics</h1>
    <p class="max-w-4xl text-sm">
      BLS's yearly survey of employers: how many jobs each occupation holds and what they pay,
      across the nation and by industry, public or private employer, state and metro, every May from
      2011.
      {#await occupations then o}
        In May {YEAR}: {formatJobs(o.all.jobs)} jobs in {formatCount(
          o.detailed.length + o.hourly.length,
        )} detailed occupations, the median job paying {formatDollars(o.all.median)} a year.
      {/await}
    </p>
    <p class="max-w-4xl text-sm text-[#666]">
      The page goes from the occupations, to how they changed over fifteen years, to who employs
      them, to where. Jobs are wage-and-salary jobs (no self-employed) and pay is in nominal
      dollars. Each May is its own photograph: occupations were reclassified in May 2019 and the
      estimation method changed in May 2021, so a line can jump there. Most charts show May {YEAR},
      the first in which BLS published pay above its ceiling ({formatDollars(CEILING)} a year in 2022
      to 2024).
    </p>
  </header>
  <JobsByPay />
  <PayRanges />
  <GroupsOverTime />
  <PayGrowthByLevel />
  <StaffingMatrix />
  <IndustryPremium />
  <PublicPrivate />
  <StateSpecialisation />
  <MetroSize />
  <StateWageFloor />
</main>
