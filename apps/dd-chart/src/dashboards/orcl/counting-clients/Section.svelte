<script lang="ts">
  // What "a client" counts in the register: the declarations on the returns counted five ways on
  // one scale, with one company's spellings beside them. Every number in the words is read from
  // the data once it is in.
  import { FIRST_QUARTER, LAST_QUARTER, POLICY_CONNECT, POLICY_CONNECT_DECK } from "../data";
  import { firmShort, formatCount, formatPercent, formatQuarters, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { inWords, loadCounting, span, timesSmaller, type Counting } from "./load";

  const load = loadCounting();
  // The title and the deck quote the data, so they follow it; a failure is Frame's to show.
  let counting = $state.raw<Counting>();
  load.then(
    (read) => {
      counting = read;
    },
    () => undefined,
  );

  /** What the title and the deck say while the data is read: the register as read on 21 Dec 2026. */
  const AS_READ = {
    low: 1_302,
    high: 31_275,
    first: FIRST_QUARTER,
    last: LAST_QUARTER,
    ways: 5,
    spellings: 4,
  } as const;
  const said = $derived(
    counting === undefined
      ? AS_READ
      : {
          low: counting.low,
          high: counting.high,
          first: counting.first,
          last: counting.last,
          ways: counting.counts.filter((c) => c.kind === "rung").length,
          spellings: counting.example.spellings.length,
        },
  );
  const title = $derived(
    `How many clients? From ${formatCount(said.low)} to ${formatCount(said.high)}, depending on what is counted`,
  );
  const deck = $derived(
    `The clients named on returns from ${formatQuarters(said.first, said.last)}, counted ${inWords(said.ways)} ways on one scale, beside the ${inWords(said.spellings)} spellings of one company; ${POLICY_CONNECT_DECK.included}.`,
  );

  // The grey bar of the quarterly files holds firms with no page, so the caveat is the rungs' alone.
  const note = $derived(
    `Folding spellings sets a floor on duplication: it cannot join a renamed client or a parent and its subsidiary. Firms that left before February 2025 are in none of the ${inWords(said.ways)} counts (chart 1).`,
  );

  /** Above the table: the three publications of one set of declarations. Under it: the names. */
  const words = ({
    added,
    agreement,
    files,
    funded,
    ...c
  }: Counting): { caption: string[]; detail: string[] } => ({
    caption: [
      `The returns, the clients’ own pages and the quarterly files are one set of declarations published three ways: adding the three would give ${formatCount(added)}. The ${inWords(files.fragments)} fragments among the quarterly files hold ${plural(files.inFragments, "declaration")}${files.test === "" ? "" : `, and the files also hold the Registrar’s test entry, ‘${files.test}’, which is not one of the ${plural(files.noPageFirms, "firm")} with no page of their own`}. In the ${inWords(agreement.quarters)} quarters where all three can be compared, ${formatCount(agreement.agreed)} of the ${formatCount(agreement.found)} declarations found in any of them (${formatPercent(agreement.agreed / agreement.found)}) are in all three, which shows that the copies match, not that a declaration is true.`,
    ],
    detail: [
      `${formatCount(c.shared)} of the ${formatCount(c.names)} client names are on more than one firm’s returns, and ${formatCount(c.oneQuarter)} (${formatPercent(c.oneQuarter / c.names)}) appear in one quarter only. ${firmShort(POLICY_CONNECT.name)} alone names ${formatCount(c.policyConnect)}. The register’s own list of client records has ${formatCount(c.records)}. With case and spacing kept exactly as typed, the ${formatCount(c.names)} names are ${formatCount(c.typed)} spellings.`,
      `The ‘Funded by’ box is free text on ${plural(funded.declarations, "declaration")} (${formatPercent(funded.declarations / funded.of)}), ${formatCount(funded.early.low)} to ${formatCount(funded.early.high)} a year before ${String(funded.early.before)} and ${formatCount(funded.late.low)} to ${formatCount(funded.late.high)} a year since ${String(funded.late.since)}, by the year of the return, though a text can have been added to an old return later, and cannot be split into funders.`,
    ],
  });
</script>

<Frame
  kind="understanding"
  position={5}
  {title}
  {deck}
  {load}
  what="client names"
  height="360px"
  {note}
>
  {#snippet children(read: Counting)}
    <Chart counting={read} />
  {/snippet}
  {#snippet table(read: Counting)}
    <TableView
      summary="{read.counts.length} rows of the ladder and the {inWords(
        read.example.spellings.length,
      )} spellings"
      {...words(read)}
    >
      <thead>
        <tr>
          <th>What is counted</th>
          <th>Count</th>
          <th>Times smaller than declarations</th>
          <th class="text-left">How it is counted</th>
        </tr>
      </thead>
      <tbody>
        {#each read.counts as count (count.id)}
          <tr class="align-top">
            <td class="whitespace-nowrap">{count.name}</td>
            <td class="whitespace-nowrap"
              >{count.kind === "none" ? "cannot be counted" : formatCount(count.value)}</td
            >
            <td
              >{count.kind === "rung" && count.id !== "declarations"
                ? timesSmaller(count, read.high)
                : ""}</td
            >
            <td class="min-w-64 text-left">{count.how}</td>
          </tr>
        {/each}
      </tbody>
      <tbody>
        <tr>
          <th colspan="4" class="text-left">
            The {inWords(read.example.spellings.length)} spellings: declarations under each client name
          </th>
        </tr>
        {#each read.example.spellings as spelling (spelling.name)}
          <tr class="align-top">
            <td class="whitespace-nowrap">‘{spelling.name}’</td>
            <td>{formatCount(spelling.declarations)}</td>
            <td></td>
            <td class="text-left">{plural(spelling.firms, "firm")}, {span(spelling)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
