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

<!-- What the data says, then how it is made: the count of jobs, where the jobs are and how widely
  they grow, what they pay and who holds them; then the two things that stand between the payrolls
  and a month's headline, the seasonal adjustment and the sample. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Current Employment Statistics</h1>
    <p class="max-w-4xl text-sm">The survey of employers behind the monthly US jobs report.</p>
  </header>
  <Downturns />
  <IndustryMix />
  <GrowthHeatmap />
  <Breadth />
  <IndustryProfiles />
  <RealPay />
  <WomenShare />
  <Seasons />
  <SurveyResponse />
</main>
