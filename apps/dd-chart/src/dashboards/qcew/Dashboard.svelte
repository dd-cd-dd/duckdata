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

<!-- The order is the argument, one measure at a time: jobs through time (by employer, by sector in
     each downturn, by month of the year); the workplaces that hold them; what they pay, by
     industry and then by state; where they are, county by county; and last what the tax records
     add and what BLS withholds. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Quarterly Census of Employment and Wages</h1>
    <p class="max-w-4xl text-sm">
      Nearly every US job, counted from the reports employers file for unemployment insurance.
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
