<script lang="ts">
  import CrossBorderOwnership from "./cross-border-ownership/Section.svelte";
  import { KINDS } from "./data";
  import GrowthOfLeis from "./growth-of-leis/Section.svelte";
  import HmdaLendersByParent from "./hmda-lenders-by-parent/Section.svelte";
  import InsideAGroup from "./inside-a-group/Section.svelte";
  import KindsOfEntity from "./kinds-of-entity/Section.svelte";
  import OrclClientsInGleif from "./orcl-clients-in-gleif/Section.svelte";
  import WhereEntitiesAre from "./where-entities-are/Section.svelte";
  import WhoNamesAParent from "./who-names-a-parent/Section.svelte";

  /** The eight charts by their place on the page, under a short name each, in its two parts. */
  const PARTS = [
    {
      kind: KINDS.gleif,
      first: 1,
      charts: [
        "Where entities are",
        "When LEIs were issued",
        "Kinds and ages",
        "Who names a parent",
        "Ownership across borders",
        "Inside a group",
      ],
    },
    { kind: KINDS.mapping, first: 7, charts: ["US mortgage lenders", "UK lobbyists' clients"] },
  ] as const;

  /** Brings a chart into view: "#/gleif/6" is the sixth, on arriving and on a click. */
  let main = $state.raw<HTMLElement>();
  function show(hash: string): void {
    const position = hash.slice(2).split("/")[1] ?? "";
    if (/^\d+$/.test(position))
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
        Who is who, and who owns whom: 3.5 million legal entities
      </h1>
      <p class="max-w-4xl text-sm">
        A Legal Entity Identifier (LEI) is a 20-character code for one legal entity: a company, a
        fund, a town, a church. GLEIF, the foundation that runs the system, publishes every one ever
        issued, with the parents, managers and head offices the entities name. This page reads its
        files of 30 December 2026: first how far they reach and how entities are tied together, then
        what they add to two other public datasets.
      </p>
    </div>
    <nav class="font-chart space-y-1 text-sm" aria-label="Charts">
      {#each PARTS as part (part.kind)}
        <p class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span class="text-xs font-semibold tracking-wider text-secondary uppercase">
            {part.kind}
          </span>
          {#each part.charts as chart, i (chart)}
            <!-- The click too: a link to the chart already in the hash changes nothing to listen for. -->
            <a
              href="#/gleif/{part.first + i}"
              class="py-1 whitespace-nowrap underline sm:py-0"
              onclick={(event) => {
                show(event.currentTarget.hash);
              }}>{part.first + i} {chart}</a
            >
          {/each}
        </p>
      {/each}
    </nav>
  </header>

  <section class="space-y-6" aria-labelledby="gleif-breadth">
    <h2 id="gleif-breadth" class="text-xl font-semibold">How far the register reaches</h2>
    <WhereEntitiesAre />
    <GrowthOfLeis />
    <KindsOfEntity />
  </section>

  <section class="space-y-6" aria-labelledby="gleif-ties">
    <h2 id="gleif-ties" class="text-xl font-semibold">How entities are tied together</h2>
    <!-- How much of the register names a parent at all: what the next two can and cannot show. -->
    <WhoNamesAParent />
    <CrossBorderOwnership />
    <InsideAGroup />
  </section>

  <section class="space-y-6" aria-labelledby="gleif-mappings">
    <div class="space-y-1.5">
      <h2 id="gleif-mappings" class="text-xl font-semibold">What it adds to other data</h2>
      <p class="max-w-4xl text-sm">
        Two first mappings. US mortgage lenders file under their LEI, so they join directly; the
        clients of UK lobbyists are typed names, so they are matched by name.
      </p>
    </div>
    <HmdaLendersByParent />
    <OrclClientsInGleif />
  </section>
</main>
