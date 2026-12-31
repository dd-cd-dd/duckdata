<script lang="ts">
  import { SURVIVORSHIP_POINTER } from "../data";
  import {
    capital,
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    formatQuarters,
    inWords,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { BANDS, loadGrid, type Grid } from "./load";

  const finding = (grid: Grid): string => {
    const mostlyNil = grid.rows.filter((row) => row.band === 2);
    const theirs = mostlyNil.reduce((sum, row) => sum + row.nil, 0);
    return `Of ${formatCount(grid.returns)} returns from ${plural(grid.rows.length, "firm")}, ${inWords(Math.round((grid.counts.nil / grid.returns) * 10))} in ten say nil, and ${plural(mostlyNil.length, "firm")} filed ${formatPercentWhole(theirs / grid.counts.nil)} of the nil ones`;
  };
</script>

<!-- The chart is 304 rows of 2 px with its bands and strip, or of 1 px on a narrow page. -->
<Frame
  position={2}
  title="What every firm's return said, quarter by quarter"
  {finding}
  deck={(grid: Grid) =>
    `A row for each firm and a column for each quarter, ${formatQuarters(grid.from, grid.to)}; each cell is coloured by what that return says.`}
  load={loadGrid()}
  what="returns by firm and quarter"
  height="clamp(458px, calc((100vw - 700px) * 1000), 758px)"
  note={(grid: Grid) =>
    `Of the ${formatCount(grid.rows.length)} first returns, ${formatCount(grid.first.before)} are for the quarter before the firm registered and ${formatCount(grid.first.nil)} say nil. An empty cell does not say why there is no return; ${SURVIVORSHIP_POINTER}.`}
>
  {#snippet children(grid: Grid)}
    <Chart {grid} />
  {/snippet}
  {#snippet table(grid: Grid)}
    <TableView
      summary={plural(grid.rows.length, "firm")}
      caption={[
        `Of the ${formatCount(grid.returns)} returns, ${formatCount(grid.counts.clients)} name clients, ${formatCount(grid.counts.nil)} are nil and ${formatCount(grid.counts.blank)} are blank. Where a firm shows a quarter twice, its cell takes the return naming more clients; the counts include both.`,
        `Left on is a ceasing day up to ${formatDay(grid.readOn)}, when the register was read.`,
      ]}
    >
      <thead>
        <tr>
          <th>Firm</th>
          <th class="text-left">Band</th>
          <th>First return</th>
          <th>Last return</th>
          <th>Returns</th>
          <th>Nil</th>
          <th>Nil share</th>
          <th>Left on</th>
        </tr>
      </thead>
      <tbody>
        {#each grid.rows as { firm, ...row } (firm.id)}
          <tr>
            <td>{firm.name}</td>
            <td class="text-left whitespace-nowrap">{capital(BANDS[row.band])}</td>
            <td>{formatQuarter(row.first)}</td>
            <td>{formatQuarter(row.last)}</td>
            <td>{formatCount(row.returns)}</td>
            <td>{formatCount(row.nil)}</td>
            <td>{formatPercent(row.nil / row.returns)}</td>
            <td>{firm.left && firm.ceased !== undefined ? formatDay(firm.ceased) : ""}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
