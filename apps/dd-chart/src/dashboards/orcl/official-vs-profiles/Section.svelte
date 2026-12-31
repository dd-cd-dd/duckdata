<script lang="ts">
  // Chart 1: how big the register was, by the Registrar's own count of each 31 March, and how much
  // of it the data can still show. It owns the caveat every later count over time leans on: firms
  // that left before the first ceasing day on record are gone with all their returns.
  import { toDate } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatQuarter,
    formatSigned,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRegister, type Register } from "./load";

  /** The method, what the gap is and is not, the borrowed counts, and who left. */
  const caption = ({ ceasing, fileOnly, leavers, years }: Register): string[] => [
    `A firm is on the data's line at a 31 March when its registration day is that day or earlier and it has no ceasing day or a later one. ${plural(ceasing.firms, "firm has", "firms have")} a ceasing day, the earliest ${formatDay(ceasing.earliest)}. ${plural(fileOnly, "firm is", "firms are")} named only by the Registrar's files, have no dates and are on neither line.`,
    "The gap is a difference of two counts, not a list of firms. The data's line can run high: a firm that left and rejoined can keep its first registration day and is then counted through its absence.",
    ...years
      .filter((y) => !y.ownStatement)
      .map(
        (y) =>
          `The count of ${formatCount(y.count)} for ${formatDay(y.day)} is read from the ${y.statedIn} statement, so its point is hollow.`,
      ),
    `Of the ${plural(leavers.all.filed, "firm")} with a return for ${formatQuarter(leavers.quarter)}, ${formatCount(leavers.all.left)} have left the register: ${formatCount(leavers.small.left)} of ${formatCount(leavers.small.filed)} that named one client or none, ${formatCount(leavers.middling.left)} of ${formatCount(leavers.middling.filed)} that named two to five and ${formatCount(leavers.large.left)} of ${formatCount(leavers.large.filed)} that named six or more.`,
  ];
</script>

<Frame
  position={1}
  title="The Registrar's count of firms each 31 March, and the firms the data shows"
  finding={({ widest, last }: Register) =>
    `The register held ${formatCount(widest.count)} firms in ${String(widest.year)} and ${formatCount(last.count)} in ${String(last.year)}; for ${String(widest.year)} the data shows only ${formatCount(widest.shown)}`}
  deck="Firms on the register each 31 March: the Registrar's own count, from the statements of accounts, against the firms the data still shows as registered that day."
  load={loadRegister()}
  what="the Registrar's counts and the firms"
  height="360px"
  note={({ ceasing, leavers }: Register) =>
    `Before ${String(toDate(ceasing.earliest).getUTCFullYear())} the gap is firms that left and were removed with their returns, so counts over time taken from the returns start too low. Of ${formatCount(leavers.all.left)} firms that filed for ${formatQuarter(leavers.quarter)} and have since left, ${formatCount(leavers.small.left)} named one client or none on it, against ${formatCount(leavers.small.filed)} of all ${formatCount(leavers.all.filed)}.`}
>
  {#snippet children(register: Register)}
    <Chart {register} />
  {/snippet}
  {#snippet table(register: Register)}
    <TableView summary="{register.years.length} years" caption={caption(register)}>
      <thead>
        <tr>
          <th>31 March</th>
          <th>The Registrar's count</th>
          <th>Firms the data still shows</th>
          <th>Short of the count</th>
          <th>Share short</th>
        </tr>
      </thead>
      <tbody>
        {#each register.years as y (y.year)}
          <tr>
            <td>{formatDay(y.day)}</td>
            <td>{formatCount(y.count)}</td>
            <td>{formatCount(y.shown)}</td>
            <td>{y.missing < 0 ? formatSigned(y.missing) : formatCount(y.missing)}</td>
            <td>{y.missing > 0 ? formatPercent(y.missing / y.count) : "–"}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
