<script lang="ts">
  import AgeByProduct from "./age-by-product/Section.svelte";
  import ClosingCostsByLoanSize from "./closing-costs-by-loan-size/Section.svelte";
  import { loadYears } from "./data";
  import DenialByNeighbourhood from "./denial-by-neighbourhood/Section.svelte";
  import DenialByRaceAndProduct from "./denial-by-race-and-product/Section.svelte";
  import FilingsByYear from "./filings-by-year/Section.svelte";
  import { formatCompact, formatCount } from "./format";
  import LenderBusinessModels from "./lender-business-models/Section.svelte";
  import LenderRanks from "./lender-ranks/Section.svelte";
  import ProductsByLender from "./products-by-lender/Section.svelte";
  import RatesByYear from "./rates-by-year/Section.svelte";
  import StatesValueAndActivity from "./states-value-and-activity/Section.svelte";
  import UnderwritingThresholds from "./underwriting-thresholds/Section.svelte";
  import VolumeByPurpose from "./volume-by-purpose/Section.svelte";

  // How much there is, from the years read the charts share (so it costs nothing more): the second
  // sentence of the header, left out while it loads and if it fails, when the first chart says why.
  const extent = loadYears().then(
    (years) => {
      const [first, last] = [years[0], years.at(-1)];
      if (first === undefined || last === undefined) return "";
      const records = years.reduce((sum, y) => sum + y.records, 0);
      return `The lake holds ${formatCompact(records)} records for ${String(first.year)} to ${String(last.year)}, ${formatCompact(last.records)} of them filed by ${formatCount(last.filers)} lenders for ${String(last.year)}.`;
    },
    () => "",
  );
</script>

<!-- The order is the argument. First what the data is: where the records come from, and what a
     record is. Then the whole span: the refinance wave, the rates that made and ended it, where
     activity ended lower, and the lenders that rose through it. Then the latest year in close-up,
     in the order of a loan's life: the lender and what each kind of lender makes, the lender's
     business model, the borrower and the product, the ratios it is underwritten to, who is denied
     and where, and what closing costs. -->
<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">HMDA mortgage applications</h1>
    <p class="max-w-4xl text-sm">
      Under the Home Mortgage Disclosure Act every larger US lender files a record of each mortgage
      application it took and each loan it bought: the lender, the applicants, the loan and its
      terms, the property and how the application ended.
      {#await extent then sentence}{sentence}{/await}
    </p>
    <p class="max-w-4xl text-sm text-[#666]">
      Read down the page: first where the records come from and what a record is, who files them and
      what they leave out; then every year, for the refinance wave, the interest rates that made and
      ended it, where activity fell and which lenders rose; then the latest year alone, opening with
      who makes which loans, and following a loan from its lender and borrower through underwriting
      and denial to the closing table. Hover a mark for its figures; every chart has a table view
      beneath it. Each section reads its data when it scrolls into view, the largest well over 100
      MB: seconds on a fast connection, longer on a slow one.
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
