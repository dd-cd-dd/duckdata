<script lang="ts">
  // What "a client" counts in the register: the same client rows counted by unit, by spelling and
  // by period, with one name's spellings beside them. Every number in the words is the lake's.
  import { POLICY_CONNECT } from "../data";
  import { formatCount, formatDay, formatPercent, formatQuarter, formatQuarters } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadCounting, type Counting } from "./load";

  const load = loadCounting();
  // The title and the note quote the lake, so they wait for it; a failure is Frame's to show.
  let counting = $state.raw<Counting>();
  load.then(
    (read) => {
      counting = read;
    },
    () => undefined,
  );

  const title = $derived(
    counting === undefined
      ? "How many clients? Each count is right for its unit, and none counts organisations"
      : `How many clients? ${formatCount(counting.rows)} rows, ${formatCount(counting.pairs)} firm-client pairs, ${formatCount(counting.names)} names, or ${formatCount(counting.namesLast)} names in ${formatQuarter(counting.last)}: each is right for its unit, and none counts organisations`,
  );
  const deck = $derived(
    `The clients named on quarterly returns ${counting === undefined ? "" : `for ${formatQuarters(counting.first, counting.last)} `}in the UK Register of Consultant Lobbyists as it shows them today, counted three ways, under four readings of the spelling and over three periods; the register gives a client no identifier, so no bar counts organisations.`,
  );
  /** The note is a prop Frame takes or does not: none until the lake has answered. */
  const noted = $derived(
    counting === undefined
      ? {}
      : {
          note: [
            `The two hatched bars, marked ‘our folding’, are written for this chart and catch only part of the respelling: they cannot see a client renamed in words${counting.renamed.length === 2 ? ` (${counting.renamed.map((name) => `‘${name}’`).join(" and ")})` : ""}, a parent and its subsidiary or a merger, and they can wrongly join two bodies that share a short name.`,
            `A longer period always gives more names: ${formatCount(counting.oneQuarter)} of the ${formatCount(counting.names)} (${formatPercent(counting.oneQuarter / counting.names)}) appear in one quarter only, some of them the same client retyped.`,
            "A name is whatever the firm typed as its client: a company, a coalition, a parliamentary group.",
            `Every count is of firms that still have a profile on the register: those that left before ${formatDay(counting.earliestCeased)} have none and are missing with all their clients${counting.missing.length === 0 ? "" : `, and no profile shows ${counting.missing.map(formatQuarter).join(" or ")}`}. So every count over all ${String(counting.last - counting.first + 1 - counting.missing.length)} quarters is short of what was declared, the ${formatCount(counting.names)} names among them.`,
            `One firm, ${POLICY_CONNECT.name}, lists ${formatCount(counting.policyConnect)} of the names.`,
          ].join(" "),
        },
  );
</script>

<Frame {title} {deck} {load} what="client names" height="540px" {...noted}>
  {#snippet children(read: Counting)}
    <Chart counting={read} />
  {/snippet}
  {#snippet table(read: Counting)}
    <TableView
      summary="{read.ladders.reduce((n, ladder) => n + ladder.rungs.length, 0)} bars of the ladder"
    >
      <thead>
        <tr>
          <th>Group</th>
          <th class="text-left">Bar</th>
          <th>Count</th>
          <th>Fewer than the bar above</th>
        </tr>
      </thead>
      <tbody>
        {#each read.ladders as ladder (ladder.id)}
          {#each ladder.rungs as rung (rung.id)}
            <tr>
              <td>{ladder.title}</td>
              <td class="text-left"
                >{rung.label}{#if rung.mark !== ""}<span class="text-secondary">, {rung.mark}</span
                  >{/if}</td
              >
              <td>{formatCount(rung.value)}</td>
              <td>{rung.fewer > 0 ? formatCount(rung.fewer) : ""}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
    <TableView
      summary="{formatCount(read.shared)} names that share a folded key, in {formatCount(
        read.folds.length,
      )} groups"
    >
      <thead>
        <tr>
          <th>Key with legal form folded</th>
          <th class="text-left">Key with punctuation folded</th>
          <th class="text-left">Name</th>
          <th>Client rows</th>
          <th>Firms</th>
          <th>Quarters</th>
          <th>Client record</th>
        </tr>
      </thead>
      <tbody>
        {#each read.folds as fold (fold.key)}
          {#each fold.names as name, i (name.name)}
            <tr>
              <td class={[i > 0 && "text-secondary"]}>{fold.key}</td>
              <td class="text-left">{name.punct}</td>
              <td class="text-left">{name.name}</td>
              <td>{formatCount(name.rows)}</td>
              <td>{formatCount(name.firms)}</td>
              <td>{formatCount(name.quarters)}</td>
              <td>{name.record ? "yes" : "none"}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
