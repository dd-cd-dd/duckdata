<script lang="ts">
  // The one chart of change, not level: each quarter against the one before among the same firms,
  // with the four general elections marked. The elections are typed into load.ts, not read; every
  // figure in the words comes from the changes the chart draws (words.ts).
  import { formatCount, formatDay, formatPercent, formatQuarter, formatSigned } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { level, loadChanges, type Change, type Changes } from "./load";
  import { deck, note, title } from "./words";

  const load = loadChanges();
  /** The changes once read, for the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Changes>();
  void load.then(
    (model) => (read = model),
    () => undefined,
  );
  /** The table's word for a quarter of the eight: which it is, and of which election. */
  const flag = (c: Change): string =>
    c.election === undefined
      ? ""
      : `${c.flag === "election" ? "campaign" : "after"}, polled ${formatDay(c.election.polled)}`;
</script>

<Frame
  title={title(read)}
  deck={deck(read)}
  {load}
  what="quarters to compare"
  height="500px"
  note={note(read)}
>
  {#snippet children(model: Changes)}
    <Chart {model} />
  {/snippet}
  {#snippet table(model: Changes)}
    <TableView summary="{model.changes.length} quarters, each with its own set of firms">
      <thead>
        <tr>
          <th>Quarter</th>
          <th>Change</th>
          <th class="text-left">Election</th>
          <th>Firms</th>
          <th>Clients, before to now</th>
          <th>Of pre-campaign level</th>
          <th>Clients to none</th>
          <th>None to clients</th>
          <th>First returns left out</th>
          <th>Firms filing nil</th>
        </tr>
      </thead>
      <tbody>
        {#each model.changes as c (c.quarter)}
          {@const run = model.runs.find((r) => r.after === c)}
          <tr>
            <td class="whitespace-nowrap">{formatQuarter(c.quarter)}</td>
            <td>{formatSigned(c.change * 100, 1)}%</td>
            <td class="min-w-44 text-left">{flag(c)}{c.fromFirst ? ", from first returns" : ""}</td>
            <td>{formatCount(c.firms)}</td>
            <td class="whitespace-nowrap">{formatCount(c.before)} → {formatCount(c.after)}</td>
            <td>{run === undefined ? "" : formatPercent(level(run), 0)}</td>
            <td>{formatCount(c.wentToNone)} of {formatCount(c.hadClients)}</td>
            <td>{formatCount(c.cameBack)} of {formatCount(c.hadNone)}</td>
            <td>{formatCount(c.joiners)}</td>
            <td class="whitespace-nowrap"
              >{formatPercent(c.nil / c.filers)} ({formatCount(c.nil)} of {formatCount(
                c.filers,
              )})</td
            >
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
