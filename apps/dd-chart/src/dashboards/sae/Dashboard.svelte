<script lang="ts">
  import CovidShockRecovery from "./covid-shock-recovery/Section.svelte";
  import DiffusionBreadth from "./diffusion-breadth/Section.svelte";
  import HoursVsPay from "./hours-vs-pay/Section.svelte";
  import IndustryShift from "./industry-shift/Section.svelte";
  import MetroPayVsSize from "./metro-pay-vs-size/Section.svelte";
  import MetroSpecialisation from "./metro-specialisation/Section.svelte";
  import NycIndustries from "./nyc-industries/Section.svelte";
  import SeasonalShapes from "./seasonal-shapes/Section.svelte";
  import StateGrowthHeatmap from "./state-growth-heatmap/Section.svelte";
  import StateJobsLongRun from "./state-jobs-long-run/Section.svelte";
</script>

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">State and metro employment</h1>
    <p class="max-w-4xl text-sm">
      BLS State and Area Employment: jobs, hours and earnings for every state and metro, from the
      lake's bls.sae tables.
    </p>
  </header>
  <StateJobsLongRun />
  <StateGrowthHeatmap />
  <DiffusionBreadth />
  <CovidShockRecovery />
  <MetroSpecialisation />
  <IndustryShift />
  <NycIndustries />
  <MetroPayVsSize />
  <HoursVsPay />
  <SeasonalShapes />
</main>
