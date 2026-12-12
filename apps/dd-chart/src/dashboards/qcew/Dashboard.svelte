<script lang="ts">
  import CountyJobChange from "./county-job-change/Section.svelte";
  import CountySizePay from "./county-size-pay/Section.svelte";
  import { loadNational, loadQuarterly } from "./data";
  import Disclosure from "./disclosure/Section.svelte";
  import { formatCompact, formatDollarsShort, formatQuarter } from "./format";
  import IndustryPayLadder from "./industry-pay-ladder/Section.svelte";
  import JobsByEmployer from "./jobs-by-employer/Section.svelte";
  import RecessionFingerprints from "./recession-fingerprints/Section.svelte";
  import SeasonalCalendar from "./seasonal-calendar/Section.svelte";
  import StateSectorPay from "./state-sector-pay/Section.svelte";
  import UnemploymentInsurance from "./unemployment-insurance/Section.svelte";
  import WorkplaceSize from "./workplace-size/Section.svelte";

  // How much there is, from the two national reads the charts share (so it costs nothing more, and
  // the quarterly one, the first chart's, is still asked for first): the header's second sentence,
  // left out while they load and if one fails, when its chart says why.
  const extent = Promise.all([loadQuarterly(), loadNational()]).then(
    ([quarters, national]) => {
      const all = national.rows.find((r) => r.level === "total" && r.year === national.latest);
      const span = quarters.filter((r) => r.level === "total").map((r) => r.quarter);
      return all === undefined || span.length === 0
        ? ""
        : `In ${String(all.year)} it counted ${formatCompact(all.establishments)} workplaces, ${formatCompact(all.jobs)} jobs and ${formatDollarsShort(all.wages)} in wages; its quarters run from ${formatQuarter(Math.min(...span))} to ${formatQuarter(Math.max(...span))}.`;
    },
    () => "",
  );
</script>

<!-- The order is the argument, one measure at a time: jobs through time (by employer, by sector in
     each downturn, by month of the year); the workplaces that hold them; what they pay, by
     industry and then by state; where they are, county by county; and last what the tax records
     add and what BLS withholds. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Quarterly Census of Employment and Wages</h1>
    <p class="max-w-4xl text-sm">
      BLS's count of every job covered by unemployment insurance, about 95% of US civilian wage and
      salary jobs, taken from the reports employers file for the tax: workplaces, jobs in each month
      and wages, by industry, kind of employer and place, down to the county.
      {#await extent then sentence}{sentence}{/await}
    </p>
    <p class="max-w-4xl text-sm text-[#666]">
      Read down the page: jobs through time, the workplaces that hold them, what they pay by
      industry and by state, where they are by county, and last what the tax records add and what
      BLS withholds. Nothing is seasonally adjusted and dollars are nominal. Hover a mark for its
      figures; every chart has a table view beneath it.
    </p>
  </header>
  <JobsByEmployer />
  <RecessionFingerprints />
  <SeasonalCalendar />
  <WorkplaceSize />
  <IndustryPayLadder />
  <StateSectorPay />
  <CountySizePay />
  <CountyJobChange />
  <UnemploymentInsurance />
  <Disclosure />
</main>
