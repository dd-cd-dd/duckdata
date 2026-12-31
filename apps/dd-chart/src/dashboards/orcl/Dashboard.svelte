<script lang="ts">
  import BookSizeViolin from "./book-size-violin/Section.svelte";
  import CountingClients from "./counting-clients/Section.svelte";
  import { FIRST_QUARTER, lastQuarter, loadFirms, loadReturns, readDay } from "./data";
  import ElectionQuarters from "./election-quarters/Section.svelte";
  import FirmQuarterGrid from "./firm-quarter-grid/Section.svelte";
  import { formatDay, formatQuarters } from "./format";
  import GovernmentsAsClients from "./governments-as-clients/Section.svelte";
  import NamedPenalties from "./named-penalties/Section.svelte";
  import OfficersVsClients from "./officers-vs-clients/Section.svelte";
  import OfficialVsProfiles from "./official-vs-profiles/Section.svelte";
  import OneQuarterTreemap from "./one-quarter-treemap/Section.svelte";
  import PolicyConnectShare from "./policy-connect-share/Section.svelte";

  /** The ten charts in order: down the register's own hierarchy, then one checkable fact each. */
  const HALVES = [
    {
      heading: "What the register holds",
      charts: [
        { name: "Firms on the register", Section: OfficialVsProfiles },
        { name: "Every return", Section: FirmQuarterGrid },
        { name: "One quarter in full", Section: OneQuarterTreemap },
        { name: "Length of client lists", Section: BookSizeViolin },
        { name: "Counting clients", Section: CountingClients },
      ],
    },
    {
      heading: "What stands out",
      charts: [
        { name: "Policy Connect", Section: PolicyConnectShare },
        { name: "Election quarters", Section: ElectionQuarters },
        { name: "Governments as clients", Section: GovernmentsAsClients },
        { name: "Officers and clients", Section: OfficersVsClients },
        { name: "Penalties", Section: NamedPenalties },
      ],
    },
  ] as const;

  /** What the page covers; a failed read is each chart's to show. */
  const covers = Promise.all([loadReturns(), loadFirms()]).then(
    ([returns, firms]) =>
      ` for ${formatQuarters(FIRST_QUARTER, lastQuarter(returns))}, as the register showed it on ${formatDay(readDay(firms))}`,
    () => "",
  );

  /** Brings a chart into view: "#/orcl/7" is the seventh, on arriving and on a click. */
  let main = $state.raw<HTMLElement>();
  function show(hash: string): void {
    const position = /^#\/\w+\/(\d+)$/.exec(hash)?.[1];
    if (position !== undefined)
      main?.querySelector(`section[data-position="${position}"]`)?.scrollIntoView();
  }
  $effect(() => {
    show(location.hash);
  });
</script>

<svelte:window
  onhashchange={() => {
    show(location.hash);
  }}
/>

<main bind:this={main} class="mx-auto max-w-7xl space-y-12 px-4 pb-16 text-ink">
  <header class="space-y-4">
    <div class="space-y-1.5">
      <h1 class="text-2xl font-semibold">
        Who lobbies for whom: the UK register of consultant lobbyists
      </h1>
      <p class="max-w-4xl text-sm">
        Firms paid to lobby UK ministers and permanent secretaries on someone else's behalf must
        register and, every quarter, name their clients or file a nil return: a declaration that no
        communication of theirs met the Act's definition of lobbying. This page reads everything
        they declared{#await covers then text}{text}{/await}. A declaration says that a firm lobbied
        for a client in a quarter, or was paid to: not whom it lobbied, on what or for what fee.
        Lobbying by an organisation's own staff, or of anyone more junior, is not covered, and firms
        that left before February 2025 are gone from the register with all their returns.
      </p>
    </div>
    <nav class="font-chart space-y-1 text-sm" aria-label="Charts">
      {#each HALVES as half, h (half.heading)}
        <p class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span class="text-xs font-semibold tracking-wider text-secondary uppercase">
            {half.heading}
          </span>
          {#each half.charts as chart, i (chart.name)}
            {@const position = h * half.charts.length + i + 1}
            <!-- The click too: a link to the chart already in the hash changes nothing to listen for. -->
            <a
              href="#/orcl/{position}"
              class="py-1 whitespace-nowrap underline sm:py-0"
              onclick={(event) => {
                show(event.currentTarget.hash);
              }}>{position} {chart.name}</a
            >
          {/each}
        </p>
      {/each}
    </nav>
  </header>

  {#each HALVES as half (half.heading)}
    <section class="space-y-6">
      <h2 class="text-xl font-semibold">{half.heading}</h2>
      {#each half.charts as { name, Section } (name)}
        <Section />
      {/each}
    </section>
  {/each}
</main>
