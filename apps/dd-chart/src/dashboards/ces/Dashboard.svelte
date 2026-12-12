<script lang="ts">
  import Breadth from "./breadth/Section.svelte";
  import Downturns from "./downturns/Section.svelte";
  import GrowthHeatmap from "./growth-heatmap/Section.svelte";
  import IndustryMix from "./industry-mix/Section.svelte";
  import IndustryProfiles from "./industry-profiles/Section.svelte";
  import RealPay from "./real-pay/Section.svelte";
  import Seasons from "./seasons/Section.svelte";
  import SurveyResponse from "./survey-response/Section.svelte";
  import WomenShare from "./women-share/Section.svelte";
</script>

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Current Employment Statistics</h1>
    <p class="max-w-4xl text-sm text-[#666]">
      BLS's monthly survey of payrolls: jobs, hours and earnings by industry, 1939 on.
    </p>
  </header>
  <Downturns />
  <IndustryMix />
  <GrowthHeatmap />
  <Breadth />
  <Seasons />
  <IndustryProfiles />
  <RealPay />
  <WomenShare />
  <SurveyResponse />
</main>
