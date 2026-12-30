<script lang="ts">
  // How long a firm goes on naming a client once it has: a survival curve of runs of declarations,
  // with Policy Connect's membership list apart, and the same counted from a pair's first quarter
  // to its last. The title, deck and note follow the count picked and state what was read.
  import { EARLIEST_CEASED } from "../data";
  import {
    formatCount,
    formatMonth,
    formatPercent,
    formatQuarter,
    formatQuarters,
  } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    FIRMS,
    LOOK_AHEAD,
    MEASURES,
    loadSurvival,
    shareAt,
    type Firms,
    type Measure,
    type Survival,
  } from "./load";

  const load = loadSurvival();
  // Every number in the words around the chart is the lake's, so they wait for it; a failure is
  // Frame's to show.
  let survival = $state.raw<Survival>();
  load.then(
    (read) => {
      survival = read;
    },
    () => undefined,
  );
  let measure = $state<Measure>("runs");
  const COUNTS: readonly { readonly value: Measure; readonly label: string }[] = [
    { value: "runs", label: MEASURES.runs.label },
    { value: "first_to_last", label: MEASURES.first_to_last.label },
  ];
  const COLUMNS: readonly Firms[] = ["others", "policyConnect"];

  const words = $derived(MEASURES[measure]);
  const title = $derived(
    survival === undefined
      ? "How long a firm goes on naming a client"
      : words.title(
          formatPercent(shareAt(survival.curves[measure], "others", 1), 0),
          formatPercent(shareAt(survival.curves[measure], "others", 8), 0),
        ),
  );
  const deck = $derived(
    `How long a firm goes on naming the same client on its quarterly returns${
      survival === undefined ? "" : `, ${formatQuarters(survival.first, survival.last)}`
    }: ${words.deck}, for Policy Connect and for all other firms; ${words.notContract}, and the register gives no start or end of an engagement.`,
  );
  /** The note is a prop Frame takes or does not: none until the lake has answered. */
  const noted = $derived(
    survival === undefined
      ? {}
      : {
          note: [
            "A client row says the firm lobbied for the client, or was paid to, in that quarter, so a retained client can lawfully drop off a return and come back; and one message looks the same as twenty.",
            `Client names are free text: ${words.respelt}.`,
            ...(survival.unpublished.length === 0
              ? []
              : [
                  `${survival.unpublished.map(formatQuarter).join(" and ")} was never published: quarters are counted without it, so a run across it counts as unbroken.`,
                ]),
            measure === "runs"
              ? `A run still open at ${formatQuarter(survival.last)} is counted only as far as it could be seen.`
              : `A pair can still be named again after ${formatQuarter(survival.last)}: those first named after ${formatQuarter(survival.pairsBy)} are left out because they have had less time to be, and for the rest a return after a gap of more than ${String(LOOK_AHEAD / 4)} years can still be missed, so the shares are floors.`,
            `Returns are as rewritten today, and firms that left before ${formatMonth(EARLIEST_CEASED)} are absent.`,
            "That Policy Connect’s clients are the paying members of its parliamentary groups is an inference.",
          ].join(" "),
        },
  );
</script>

<Frame {title} {deck} {load} what="runs of firm and client" height="388px" {...noted}>
  {#snippet controls()}
    <RadioGroup label="Count" options={COUNTS} bind:value={measure} />
  {/snippet}
  {#snippet children(read: Survival)}
    <Chart survival={read} {measure} />
  {/snippet}
  {#snippet table(read: Survival)}
    <TableView summary="{read.curves[measure].length} steps of each line, {words.label}">
      <thead>
        <tr>
          <th rowspan="2">Quarters on</th>
          {#each COLUMNS as firms (firms)}
            <th colspan="3" class="border-l border-hairline">{FIRMS[firms].label}</th>
          {/each}
        </tr>
        <tr>
          {#each COLUMNS as firms (firms)}
            <th class="border-l border-hairline">{words.units} seen</th>
            <th>{words.still}</th>
            <th>share</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each read.curves[measure] as p (p.quartersOn)}
          <tr>
            <td>{p.quartersOn}</td>
            {#each COLUMNS as firms (firms)}
              <td class="border-l border-hairline">{formatCount(p[firms].seen)}</td>
              <td>{formatCount(p[firms].running)}</td>
              <td>{formatPercent(p[firms].share)}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
