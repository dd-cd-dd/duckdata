<script lang="ts">
  import { formatCompact, formatCount, formatMonth, formatShare } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadCells } from "./load";
  import {
    buildGrid,
    formatQuarter,
    oldest,
    sum,
    type Grid,
    type Show,
    type Totals,
  } from "./model";

  const load = loadCells().then(buildGrid);
  let show = $state<Show>("all");
  const OPTIONS: readonly { readonly value: Show; readonly label: string }[] = [
    { value: "all", label: "All releases" },
    { value: "H.8", label: "H.8 bank balance sheets" },
    { value: "Z.1", label: "Z.1 Financial Accounts" },
    { value: "Other", label: "Every other release" },
  ];

  function takeaway(t: Totals): string {
    return `Of the ${formatCompact(t.dated)} rows with a real publication date, ${formatShare(t.late, t.dated)} were published more than five years after the period they describe, and ${formatShare(t.lateH8, t.late)} of those are H.8's. In ${String(t.h8Deep)} of the ${String(t.h8Months)} months H.8 has published since its archive began, it republished figures from the 1980s.`;
  }

  /** What to look for in the current view. */
  function caption(grid: Grid): string {
    const t = grid.totals;
    const walls = `Grey is not revision: ${formatCompact(t.wallMonthRows)} rows are stamped ${formatMonth(t.wallMonth)} only because that is when the archive began tracking their series.`;
    switch (show) {
      case "all":
        return `The top edge is each quarter's first release; nothing is published before its period begins. Everything below it is history published again later: the bright slab is H.8 re-issuing its figures back to 1987 nearly every month, and the thin columns reaching 1945 are Z.1. ${walls}`;
      case "H.8":
        return "H.8's weekly balance sheets reach back to 1987, and in most months a release restates figures all the way back, so nearly every column runs from the top edge to the floor. Its archive only begins in 2012; the months that stop short are weeks of new figures only.";
      case "Z.1":
        return `Z.1 is published once a quarter, so its columns stand three months apart, and many restate figures back to 1945. ${walls}`;
      case "Other":
        return "Most of the other releases revise only their last few years. The bright block of 2014 to 2016 is the Cleveland Financial Stress Index, whose daily series were restated in full almost every day until they ended.";
    }
  }
</script>

<Frame
  title="When each number was known: observation period against publication date"
  deck="Every stored version of every value, one row each, placed by the month it was published (across) and the quarter it describes (up); colour is the number of rows in each square, on a log scale. The bars along the top count rows by month published, those at the side by quarter described. Hover or use the arrow keys for any square."
>
  <RadioGroup label="Show" options={OPTIONS} bind:value={show} />
  <Loaded {load} what="when every row of the table was published" height="760px">
    {#snippet children(grid: Grid)}
      <p class="text-sm">{takeaway(grid.totals)}</p>
      <div class="on-black">
        <Chart {grid} {show} />
      </div>
      <p class="text-sm text-secondary">{caption(grid)}</p>
      <p class="text-xs text-secondary">
        Not drawn: {formatCount(grid.totals.early)} rows published before 2010, {formatCount(
          grid.totals.ancient,
        )} more about periods before 1945, and {formatCount(grid.totals.undated)} rows of series the archive
        does not hold, which have no publication date. A quarter is dated by its first day, so "five years
        after" counts from the start of the period.
      </p>
      <TableView summary="{grid.years.length} publication years">
        <thead>
          <tr>
            {#each ["Published", "Dated rows", "Over 5 years late", "Oldest quarter restated", "First-vintage rows"] as h (h)}
              <th>{h}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each grid.years as y (y.year)}
            {@const dated = sum(y.dated, show)}
            {@const first = oldest(y, show)}
            <tr>
              <td>{y.year}</td>
              <td>{formatCount(dated)}</td>
              <td>{formatShare(sum(y.late, show), dated)}</td>
              <td>{first === undefined ? "–" : formatQuarter(first)}</td>
              <td>{formatCount(sum(y.walls, show))}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/snippet}
  </Loaded>
</Frame>
