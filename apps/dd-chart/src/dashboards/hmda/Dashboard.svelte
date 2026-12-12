<script lang="ts">
  import AgeByProduct from "./age-by-product/Section.svelte";
  import ClosingCostsByLoanSize from "./closing-costs-by-loan-size/Section.svelte";
  import DenialByNeighbourhood from "./denial-by-neighbourhood/Section.svelte";
  import DenialByRaceAndProduct from "./denial-by-race-and-product/Section.svelte";
  import LenderBusinessModels from "./lender-business-models/Section.svelte";
  import LenderRanks from "./lender-ranks/Section.svelte";
  import RatesByYear from "./rates-by-year/Section.svelte";
  import StatesValueAndActivity from "./states-value-and-activity/Section.svelte";
  import UnderwritingThresholds from "./underwriting-thresholds/Section.svelte";
  import VolumeByPurpose from "./volume-by-purpose/Section.svelte";
</script>

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">Mortgage applications</h1>
    <p class="max-w-4xl text-sm text-[#666]">
      FFIEC HMDA: every mortgage application, loan and purchase that lenders report, 2018 on, from
      the lake's ffiec.hmda tables. Each section reads its data only when it scrolls into view.
    </p>
  </header>
  <VolumeByPurpose />
  <RatesByYear />
  <LenderRanks />
  <LenderBusinessModels />
  <AgeByProduct />
  <UnderwritingThresholds />
  <DenialByRaceAndProduct />
  <DenialByNeighbourhood />
  <ClosingCostsByLoanSize />
  <StatesValueAndActivity />
</main>
