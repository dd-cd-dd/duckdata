<script lang="ts">
  import Breadth from "./breadth/Section.svelte";
  import { loadAnnual, loadMonthly } from "./data";
  import Downturns from "./downturns/Section.svelte";
  import { formatMonth } from "./format";
  import GrowthHeatmap from "./growth-heatmap/Section.svelte";
  import IndustryMix from "./industry-mix/Section.svelte";
  import IndustryProfiles from "./industry-profiles/Section.svelte";
  import RealPay from "./real-pay/Section.svelte";
  import Seasons from "./seasons/Section.svelte";
  import SurveyResponse from "./survey-response/Section.svelte";
  import WomenShare from "./women-share/Section.svelte";

  // How far the two shared reads run, for the header: the sections below make the same reads, so
  // this costs no query. Without them the header says the same less the dates.
  let span = $state.raw<{ readonly from: number; readonly to: number; readonly year: number }>();
  Promise.all([loadMonthly(), loadAnnual()]).then(
    ([months, years]) => {
      const [first, last] = [months[0], months.at(-1)];
      if (first !== undefined && last !== undefined)
        span = { from: first.month, to: last.month, year: Math.max(...years.map((r) => r.year)) };
    },
    () => (span = undefined),
  );
</script>

<!-- What the data says, then how it is made: the count of jobs, where the jobs are and how widely
  they grow, what they pay and who holds them; then the two things that stand between the payrolls
  and a month's headline, the seasonal adjustment and the sample. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Current Employment Statistics</h1>
    <p class="max-w-4xl text-sm">
      The Bureau of Labor Statistics' monthly survey of employers' payrolls, the source of the jobs
      number in each month's US jobs report. The lake holds it as four tables: jobs, hours and
      earnings by industry, month by month{span === undefined
        ? ""
        : ` from ${formatMonth(span.from)} to ${formatMonth(span.to)}`} and as annual averages{span ===
      undefined
        ? ""
        : ` to ${String(span.year)}`}; an index of how many industries are adding jobs; and the
      share of the survey's sample that had reported.
    </p>
    <p class="max-w-4xl text-sm text-[#666]">
      The page starts with the count of jobs and its downturns, goes on to which industries hold the
      jobs and how widely they grow, then to pay, hours and who does the work, and ends with how a
      month's number is made: the seasons taken out of it and the sample behind it. Hover any chart
      for its figures; a table view sits under each.
    </p>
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
