<script lang="ts">
  // One quarter of the register, whole.
  import { MISSING_QUARTER } from "../data";
  import { formatCount, formatQuarter, plural } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadQuarter, splitOf, type Quarter } from "./load";

  const load = loadQuarter();
</script>

<Frame
  position={3}
  title="One quarter in full: every client name on a return for the latest quarter"
  finding={(q: Quarter) =>
    `One quarter in full: for ${formatQuarter(q.quarter)}, ${plural(q.lists.length, "firm")} named clients ${formatCount(q.declarations)} times, ${formatCount(splitOf(q.lists.flatMap((l) => l.tiles))[0]?.count ?? 0)} for the first time`}
  deck={(q: Quarter) =>
    `Every client name on a return for ${formatQuarter(q.quarter)} (${formatCount(q.names)} different names): a tile is one name on one firm's return, a box is a firm, and a darker tile has been named by that firm for longer.`}
  {load}
  what="declarations for the latest quarter"
  height="640px"
  note="Area counts names, not lobbying or money; a respelt name counts as new."
>
  {#snippet children(quarter: Quarter)}<Chart {quarter} />{/snippet}
  {#snippet table(quarter: Quarter)}
    <TableView
      summary={plural(quarter.declarations, "declaration")}
      caption={[
        `Quarters named: the quarters up to ${formatQuarter(quarter.quarter)} for which this firm typed exactly this name. ${formatQuarter(MISSING_QUARTER)} was not published, so some counts are one short.`,
        `Nil returns: ${quarter.nil.map((f) => f.short).join(", ")}.`,
      ]}
    >
      <thead>
        <tr>
          <!-- Room for a name on one line; the text of "Funded by", on few rows, takes what is left. -->
          <th class="min-w-48">Firm</th>
          <th class="min-w-80 text-left">Client name</th>
          <th>Quarters named</th>
          <th>First named</th>
          <th class="text-left">Also named by</th>
          <th class="text-left">Funded by</th>
        </tr>
      </thead>
      <tbody>
        {#each quarter.lists.flatMap((l) => l.tiles) as tile, i (i)}
          <tr>
            <td>{tile.firm.short}</td>
            <td class="text-left">{tile.name}</td>
            <td>{formatCount(tile.quarters)}</td>
            <td>{formatQuarter(tile.first)}</td>
            <td class="text-left">{tile.also}</td>
            <td class="text-left">{tile.fundedBy}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
