<script lang="ts">
  import CovidShockRecovery from "./covid-shock-recovery/Section.svelte";
  import { loadDiffusion, loadMetros, loadStates } from "./data";
  import DiffusionBreadth from "./diffusion-breadth/Section.svelte";
  import { formatCount, formatMonth } from "./format";
  import HoursVsPay from "./hours-vs-pay/Section.svelte";
  import IndustryShift from "./industry-shift/Section.svelte";
  import MetroPayVsSize from "./metro-pay-vs-size/Section.svelte";
  import MetroSpecialisation from "./metro-specialisation/Section.svelte";
  import NycIndustries from "./nyc-industries/Section.svelte";
  import SeasonalShapes from "./seasonal-shapes/Section.svelte";
  import StateGrowthHeatmap from "./state-growth-heatmap/Section.svelte";
  import StateJobsLongRun from "./state-jobs-long-run/Section.svelte";

  // How much there is, from the reads the charts share (so it costs nothing more): the second
  // sentence of the header, left out while they load and if one fails, when its chart says why.
  const extent = Promise.all([loadStates(), loadMetros(), loadDiffusion()]).then(
    ([states, metros, months]) => {
      const years = states.map((r) => r.year);
      const latest = months.at(-1);
      return [
        `Here are its ${formatCount(new Set(states.map((r) => r.area)).size)} statewide series (the states, DC, Puerto Rico and the Virgin Islands) from ${String(Math.min(...years))}, its ${formatCount(new Set(metros.map((r) => r.area)).size)} metro areas and New York City: annual averages to ${String(Math.max(...years))}`,
        latest ? `, months to ${formatMonth(latest, true)}.` : ".",
      ].join("");
    },
    () => "",
  );
</script>

<!-- The order is the argument: where the jobs are; how downturns and recoveries spread across
     places; what each place does; what the work pays, by industry and then by place; and the
     calendar the unadjusted figures keep. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">State and metro employment</h1>
    <p class="max-w-4xl text-sm">
      BLS State and Area Employment counts nonfarm payroll jobs where the work is done, from its
      monthly survey of employers, by industry, with hours and earnings for private-sector
      employees.
      {#await extent then sentence}{sentence}{/await}
    </p>
    <p class="max-w-4xl text-sm text-[#666]">
      Read down the page: where the jobs are, how downturns and recoveries spread, what each place
      does for a living, what the work pays, and the calendar the unadjusted figures keep. Hover a
      mark for its figures; every chart has a table view beneath it.
    </p>
  </header>
  <StateJobsLongRun />
  <StateGrowthHeatmap />
  <DiffusionBreadth />
  <CovidShockRecovery />
  <MetroSpecialisation />
  <IndustryShift />
  <NycIndustries />
  <HoursVsPay />
  <MetroPayVsSize />
  <SeasonalShapes />
</main>
