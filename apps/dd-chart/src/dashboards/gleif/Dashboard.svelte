<script lang="ts">
  import type { Component } from "svelte";
  import CrossBorderOwnership from "./cross-border-ownership/Section.svelte";
  import EveryEntity from "./every-entity/Section.svelte";
  import GrowthOfLeis from "./growth-of-leis/Section.svelte";
  import HmdaLendersByParent from "./hmda-lenders-by-parent/Section.svelte";
  import InsideAGroup from "./inside-a-group/Section.svelte";
  import KindsOfEntity from "./kinds-of-entity/Section.svelte";
  import OneEntity from "./one-entity/Section.svelte";
  import OrclClientsInGleif from "./orcl-clients-in-gleif/Section.svelte";
  import WhatsInside from "./whats-inside/Section.svelte";
  import WhereEntitiesAre from "./where-entities-are/Section.svelte";
  import WhoNamesAParent from "./who-names-a-parent/Section.svelte";

  interface Part {
    readonly id: string;
    /** Before its charts in the list of them. */
    readonly short: string;
    readonly heading: string;
    readonly words?: string;
    readonly charts: readonly {
      readonly name: string;
      readonly Section: Component<{ position: number }>;
    }[];
  }
  /** The charts in the page's order, under a short name each, in its parts. */
  const PARTS: readonly Part[] = [
    {
      id: "gleif-contents",
      short: "Contents",
      heading: "What is in the data",
      charts: [
        { name: "What is said, and how often", Section: WhatsInside },
        { name: "Every entity, by kind or by tie", Section: EveryEntity },
        { name: "Look up one entity", Section: OneEntity },
      ],
    },
    {
      id: "gleif-breadth",
      short: "Reach",
      heading: "How far the register reaches",
      charts: [
        { name: "Where entities are", Section: WhereEntitiesAre },
        { name: "When LEIs were issued", Section: GrowthOfLeis },
        { name: "Kinds and ages", Section: KindsOfEntity },
      ],
    },
    {
      id: "gleif-ties",
      short: "Ties",
      heading: "How entities are tied together",
      // First how much of the register names a parent at all: what the next two can and cannot show.
      charts: [
        { name: "Who names a parent", Section: WhoNamesAParent },
        { name: "Ownership across borders", Section: CrossBorderOwnership },
        { name: "Inside a group", Section: InsideAGroup },
      ],
    },
    {
      id: "gleif-mappings",
      short: "Other data",
      heading: "What it adds to other data",
      words:
        "Two first mappings. US mortgage lenders file under their LEI, so they join directly; the clients of UK lobbyists are typed names, so they are matched by name.",
      charts: [
        { name: "US mortgage lenders", Section: HmdaLendersByParent },
        { name: "UK lobbyists' clients", Section: OrclClientsInGleif },
      ],
    },
  ];
  /** The place on the page of a part's first chart, from 1. */
  const firstOf = (part: Part): number =>
    PARTS.slice(0, PARTS.indexOf(part)).reduce((n, { charts }) => n + charts.length, 1);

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
        files of 30 December 2026: first what they hold, how far they reach and how entities are
        tied together, then what they add to two other public datasets.
      </p>
    </div>
    <nav class="font-chart space-y-1 text-sm" aria-label="Charts">
      {#each PARTS as part (part.id)}
        <p class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span class="text-xs font-semibold tracking-wider text-secondary uppercase">
            {part.short}
          </span>
          {#each part.charts as { name }, i (name)}
            <!-- The click too: a link to the chart already in the hash changes nothing to listen for. -->
            <a
              href="#/gleif/{firstOf(part) + i}"
              class="py-1 whitespace-nowrap underline sm:py-0"
              onclick={(event) => {
                show(event.currentTarget.hash);
              }}>{firstOf(part) + i} {name}</a
            >
          {/each}
        </p>
      {/each}
    </nav>
  </header>

  {#each PARTS as part (part.id)}
    <section class="space-y-6" aria-labelledby={part.id}>
      <div class="space-y-1.5">
        <h2 id={part.id} class="text-xl font-semibold">{part.heading}</h2>
        {#if part.words !== undefined}<p class="max-w-4xl text-sm">{part.words}</p>{/if}
      </div>
      {#each part.charts as { name, Section }, i (name)}
        <Section position={firstOf(part) + i} />
      {/each}
    </section>
  {/each}
</main>
