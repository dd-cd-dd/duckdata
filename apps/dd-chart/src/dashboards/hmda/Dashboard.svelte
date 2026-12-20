<script lang="ts">
  import AgeByProduct from "./age-by-product/Section.svelte";
  import ClosingCostsByLoanSize from "./closing-costs-by-loan-size/Section.svelte";
  import DenialByNeighbourhood from "./denial-by-neighbourhood/Section.svelte";
  import DenialByRaceAndProduct from "./denial-by-race-and-product/Section.svelte";
  import FilingsByYear from "./filings-by-year/Section.svelte";
  import LenderBusinessModels from "./lender-business-models/Section.svelte";
  import LenderRanks from "./lender-ranks/Section.svelte";
  import ProductsByLender from "./products-by-lender/Section.svelte";
  import RatesByYear from "./rates-by-year/Section.svelte";
  import StatesValueAndActivity from "./states-value-and-activity/Section.svelte";
  import UnderwritingThresholds from "./underwriting-thresholds/Section.svelte";
  import VolumeByPurpose from "./volume-by-purpose/Section.svelte";
</script>

<!-- The order is the argument. First what the data is: where the records come from, and what a
     record is. Then the whole span: the refinance wave, the rates that made and ended it, where
     activity ended lower, and the lenders that rose through it. Then the latest year in close-up,
     in the order of a loan's life: the lender and what each kind of lender makes, the lender's
     business model, the borrower and the product, the ratios it is underwritten to, who is denied
     and where, and what closing costs. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">HMDA mortgage applications</h1>
    <p class="max-w-4xl text-sm">
      The mortgage applications and purchased loans US lenders report under the Home Mortgage
      Disclosure Act.
    </p>
  </header>
  <FilingsByYear />
  <VolumeByPurpose />
  <RatesByYear />
  <StatesValueAndActivity />
  <LenderRanks />
  <ProductsByLender />
  <LenderBusinessModels />
  <AgeByProduct />
  <UnderwritingThresholds />
  <DenialByRaceAndProduct />
  <DenialByNeighbourhood />
  <ClosingCostsByLoanSize />
</main>
