<script lang="ts">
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
</script>

<!--
  The occupations themselves, their change over time, who employs them, then where. The wage floors
  come last: theirs is the one heavy read, which no other chart then waits behind.
-->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Occupational Employment and Wage Statistics</h1>
    <p class="max-w-4xl text-sm">
      What each occupation pays and how many jobs it holds each May, from a survey of US employers.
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
