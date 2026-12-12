<script lang="ts">
  import CountyJobChange from "./county-job-change/Section.svelte";
  import CountySizePay from "./county-size-pay/Section.svelte";
  import Disclosure from "./disclosure/Section.svelte";
  import IndustryPayLadder from "./industry-pay-ladder/Section.svelte";
  import JobsByEmployer from "./jobs-by-employer/Section.svelte";
  import RecessionFingerprints from "./recession-fingerprints/Section.svelte";
  import SeasonalCalendar from "./seasonal-calendar/Section.svelte";
  import StateSectorPay from "./state-sector-pay/Section.svelte";
  import UnemploymentInsurance from "./unemployment-insurance/Section.svelte";
  import WorkplaceSize from "./workplace-size/Section.svelte";
</script>

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Quarterly Census of Employment and Wages</h1>
    <p class="max-w-4xl text-sm text-[#666]">
      BLS's count of every job covered by unemployment insurance, from employers' tax reports:
      establishments, jobs and wages by industry, ownership and area, 1990 on.
    </p>
  </header>
  <JobsByEmployer />
  <RecessionFingerprints />
  <SeasonalCalendar />
  <IndustryPayLadder />
  <WorkplaceSize />
  <CountySizePay />
  <CountyJobChange />
  <StateSectorPay />
  <UnemploymentInsurance />
  <Disclosure />
</main>
