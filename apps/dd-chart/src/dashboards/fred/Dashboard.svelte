<script lang="ts">
  import DelinquencyVsChargeoffs from "./delinquency-vs-chargeoffs/Section.svelte";
  import MortgageHolders from "./mortgage-holders/Section.svelte";
  import MortgageRateVsFedFunds from "./mortgage-rate-vs-fed-funds/Section.svelte";
  import PublicationLagCadence from "./publication-lag-cadence/Section.svelte";
  import RateSpreadsByBorrower from "./rate-spreads-by-borrower/Section.svelte";
  import RewrittenHistory from "./rewritten-history/Section.svelte";
  import TenureByHousehold from "./tenure-by-household/Section.svelte";
  import VintageMap from "./vintage-map/Section.svelte";
  import WhatsInside from "./whats-inside/Section.svelte";
</script>

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-[#191919]">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">FRED series</h1>
    <p class="max-w-4xl text-sm text-[#666]">
      Economic series from the St. Louis Fed's FRED, with every published version of every value
      (its ALFRED vintages) and each series' release, category, source and tags.
    </p>
  </header>
  <WhatsInside />
  <MortgageRateVsFedFunds />
  <RateSpreadsByBorrower />
  <MortgageHolders />
  <DelinquencyVsChargeoffs />
  <TenureByHousehold />
  <VintageMap />
  <RewrittenHistory />
  <PublicationLagCadence />
</main>
