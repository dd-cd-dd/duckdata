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

<main class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-1.5">
    <h1 class="text-2xl font-semibold">FRED mortgage series, with every revision</h1>
    <p class="max-w-4xl text-sm">
      Mortgage series from the St. Louis Fed, with every published version of every value.
    </p>
  </header>
  <!-- What is here, by release. -->
  <WhatsInside />
  <!-- Today's values: the price, the borrowers, the holders, the losses at the banks. -->
  <MortgageRateVsFedFunds />
  <RateSpreadsByBorrower />
  <TenureByHousehold />
  <MortgageHolders />
  <DelinquencyVsChargeoffs />
  <!-- Every version: one series' vintages (the banks again), then all rows, then each release's rhythm. -->
  <RewrittenHistory />
  <VintageMap />
  <PublicationLagCadence />
</main>
