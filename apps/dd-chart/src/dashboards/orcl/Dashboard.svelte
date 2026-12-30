<script lang="ts">
  import { MediaQuery } from "svelte/reactivity";
  import BookSizeViolin from "./book-size-violin/Section.svelte";
  import CountingClients from "./counting-clients/Section.svelte";
  import ElectionQuarters from "./election-quarters/Section.svelte";
  import FirmQuarterGrid from "./firm-quarter-grid/Section.svelte";
  import GovernmentsAsClients from "./governments-as-clients/Section.svelte";
  import NamedPenalties from "./named-penalties/Section.svelte";
  import OfficersVsClients from "./officers-vs-clients/Section.svelte";
  import OfficialVsProfiles from "./official-vs-profiles/Section.svelte";
  import OneQuarterTreemap from "./one-quarter-treemap/Section.svelte";
  import PolicyConnectShare from "./policy-connect-share/Section.svelte";

  // The page's words outside its ten figures. Every figure in them is the register as read on
  // 21 Dec 2026 and is drawn, or stated in a table's caption, by the chart named after it.

  /** A sentence of the header, and the chart that draws it or states it in its table's caption. */
  interface Answer {
    readonly text: string;
    readonly chart?: number;
  }
  /** What the register can answer, each with one answer from the page. */
  const CAN = [
    {
      text: "Which firms named a given client, and in which quarters: four spellings that fold to Pfizer are on six firms' returns since 2015.",
      chart: 5,
    },
    {
      text: "Whom a firm named for any quarter from 2015 Q1 to 2026 Q3 except 2023 Q2, or that it filed a nil return (three returns in ten).",
      chart: 2,
    },
    {
      text: "How many firms were on the register each 31 March, by the Registrar's own count: 116 in 2016, 247 in 2026.",
      chart: 1,
    },
    {
      text: "How long a firm has gone on naming the same client name: 403 of the 1,357 declarations for 2026 Q3 are first-time, and one has run 45 quarters.",
      chart: 3,
    },
    {
      text: "Which quarters the same firms named fewer clients: 22% to 27% fewer in each of the last three election campaign quarters.",
      chart: 7,
    },
    {
      text: "Which firms the Registrar's accounts name as fined, when and for how much: 16 penalties from December 2015 to March 2020, ten of them £150 (none for 2016-17, one without a sum).",
      chart: 10,
    },
  ] as const satisfies readonly Answer[];
  /** What it cannot, each with why. */
  const CANNOT = [
    {
      text: "Who was lobbied, on what subject, how often, on which day or for what fee: no table holds any of it.",
    },
    {
      text: "Lobbying by an organisation's own staff, or of anyone below a minister or permanent secretary: the Act does not cover it.",
    },
    {
      text: "How many organisations are clients: a client is a typed name with no identifier of the organisation (6,776 names; four of them fold to Pfizer).",
      chart: 5,
    },
    {
      text: "What the firms that left before 13 February 2025 declared: at least 47 of the 116 firms of March 2016 are missing with every return, and the quarterly files give back only 138 declarations, from 2023 on.",
      chart: 1,
    },
    {
      text: "What a return said on the day it was filed: returns are rewritten in place without a date, and only the quarterly files, from 2023, keep an earlier version; 2023 Q2 is on no firm's page.",
      chart: 2,
    },
    {
      text: "Who has been fined since March 2020: the accounts count £27,362 collected in the six years since and name no firm.",
      chart: 10,
    },
  ] as const satisfies readonly Answer[];
  /** The two lists of the header: side by side where there is room, closed under their headings on a phone. */
  const LISTS = [
    { id: "orcl-can", heading: "What this register can tell you", answers: CAN },
    { id: "orcl-cannot", heading: "What it cannot", answers: CANNOT },
  ] as const;
  /** Whether the two lists stand open, side by side (Tailwind's md and wider). */
  const beside = new MediaQuery("min-width: 48rem");

  /** The ten charts by their place on the page, under a short name each, in the two halves. */
  const HALVES = [
    {
      kind: "About the data",
      charts: [
        "Firms on the register",
        "Every return",
        "One quarter in full",
        "Length of client lists",
        "Counting clients",
      ],
    },
    {
      kind: "Notable",
      charts: [
        "Policy Connect",
        "Election quarters",
        "Governments as clients",
        "Officers and clients",
        "Penalties",
      ],
    },
  ] as const;

  /** Brings a chart into view: "#/orcl/7" is the seventh, on arriving and on a click. */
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
        Who lobbies for whom: the UK register of consultant lobbyists
      </h1>
      <p class="max-w-4xl text-sm">
        Firms paid to lobby UK ministers and permanent secretaries on someone else's behalf must
        register and, every quarter, name their clients or file a nil return: a declaration that no
        communication of theirs met the Act's definition of lobbying. This page reads everything
        they declared for 2015 Q1 to 2026 Q3, as the register showed it on 21 December 2026. A
        declaration says that a firm lobbied for a client in a quarter, or was paid to, and nothing
        more; and firms that left before February 2025 are gone from the register with all their
        returns.
      </p>
    </div>
    <nav class="font-chart space-y-1 text-sm" aria-label="Charts">
      {#each HALVES as half, h (half.kind)}
        <p class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span class="text-xs font-semibold tracking-wider text-secondary uppercase">
            {half.kind}
          </span>
          {#each half.charts as chart, i (chart)}
            {@const position = h * half.charts.length + i + 1}
            <!-- The click too: a link to the chart already in the hash changes nothing to listen for. -->
            <a
              href="#/orcl/{position}"
              class="py-1 whitespace-nowrap underline sm:py-0"
              onclick={(event) => {
                show(event.currentTarget.hash);
              }}>{position} {chart}</a
            >
          {/each}
        </p>
      {/each}
    </nav>
    <!-- What the register can and cannot answer: two plain lists, each sentence with its chart. -->
    {#snippet answers(list: readonly Answer[])}
      <ul class="list-disc space-y-1 pl-5">
        {#each list as answer (answer.text)}
          <li>
            {answer.text}
            {#if answer.chart !== undefined}
              <a
                href="#/orcl/{answer.chart}"
                class="whitespace-nowrap underline"
                onclick={(event) => {
                  show(event.currentTarget.hash);
                }}>Chart {answer.chart}</a
              >
            {/if}
          </li>
        {/each}
      </ul>
    {/snippet}
    <div class="grid gap-x-10 gap-y-2 text-sm md:grid-cols-2 md:gap-y-4">
      {#each LISTS as list (list.id)}
        {#if beside.current}
          <section class="space-y-1.5" aria-labelledby={list.id}>
            <h2 id={list.id} class="text-base font-semibold">{list.heading}</h2>
            {@render answers(list.answers)}
          </section>
        {:else}
          <details class="space-y-1.5">
            <summary class="cursor-pointer py-1 select-none">
              <h2 class="inline text-base font-semibold">{list.heading}</h2>
            </summary>
            {@render answers(list.answers)}
          </details>
        {/if}
      {/each}
    </div>
    <p class="max-w-4xl text-sm text-secondary">
      Also held and not drawn on this page: each firm's address, company number and declared code of
      conduct, the "Funded by" text on some declarations, and the Registrar's fees, income and costs
      by year.
    </p>
  </header>

  <!-- About the data, 1 to 5: down the register's own hierarchy. -->
  <section class="space-y-6" aria-labelledby="orcl-holds">
    <h2 id="orcl-holds" class="text-xl font-semibold">What the register holds</h2>
    <!-- How many firms there were and how many the data still shows: how far to trust any count over time. -->
    <OfficialVsProfiles />
    <!-- Every return those firms filed, by how often a firm files nil, with the missing quarter in view. -->
    <FirmQuarterGrid />
    <!-- One quarter opened up, firm by firm and name by name; then the same quarter as a spread of list lengths. -->
    <OneQuarterTreemap />
    <BookSizeViolin />
    <!-- What a count of clients means: by unit, spelling, period and table. -->
    <CountingClients />
  </section>

  <!-- Notable, 6 to 10: one checkable fact each, read with the caveats above. -->
  <section class="space-y-6" aria-labelledby="orcl-stands-out">
    <h2 id="orcl-stands-out" class="text-xl font-semibold">What stands out</h2>
    <!-- One firm was nearly half of all declarations; its chart shows the 2024 dip that the next explains. -->
    <PolicyConnectShare />
    <ElectionQuarters />
    <!-- The register read for its purpose: who hired whom. -->
    <GovernmentsAsClients />
    <!-- The longest lists of partners belong to firms that file nil. -->
    <OfficersVsClients />
    <!-- Enforcement, and where the record stops naming: the page ends on a limit of the data. -->
    <NamedPenalties />
  </section>
</main>
