<script lang="ts">
  import { CRAWL_DAY, SURVIVORSHIP_POINTER } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    formatQuarters,
    plural,
  } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { STATED, loadGrid, stated, type Band, type Grid } from "./load";

  const load = loadGrid();
  /** The grid once read, for the figures in the words; `Frame` reports a failure, so it is let pass here. */
  let read = $state.raw<Grid>();
  load.then(
    (grid) => {
      read = grid;
    },
    () => undefined,
  );

  // Every figure in the title, the deck and the note is the data's own once it is read: a return is
  // rewritten in place, so a figure typed in here would come to disagree with the chart. Until
  // then they are the ones held in STATED.
  const facts = $derived(read === undefined ? STATED : stated(read));
  /** A share of the returns in tenths, as the title says it. */
  const TENTHS = [
    "fewer than one in ten",
    "one in ten",
    "two in ten",
    "three in ten",
    "four in ten",
    "five in ten",
    "six in ten",
    "seven in ten",
    "eight in ten",
    "nine in ten",
    "nearly all",
  ];
  const firms = $derived(formatCount(facts.firms));
  const title = $derived(
    `Of ${formatCount(facts.returns)} returns from ${firms} firms, ${TENTHS[facts.nilTenths] ?? ""} say nil, and ${formatCount(facts.mostlyNil.firms)} firms filed ${formatPercentWhole(facts.mostlyNil.ofNil)} of the nil ones`,
  );
  const deck = $derived(
    `A row for each firm and a column for each quarter from ${formatQuarters(facts.from, facts.to)}, coloured by what the firm's return says: clients named, nil or blank; an empty cell is no return.`,
  );
  const note = $derived(
    `A firm's first return ${facts.firstBefore * 2 > facts.firms ? "usually" : "often"} covers the quarter before it registered (${formatCount(facts.firstBefore)} of ${firms}), and ${formatCount(facts.firstNil)} of the ${firms} say nil. An empty cell does not say why there is no return; ${SURVIVORSHIP_POINTER}.`,
  );

  /** "a, b and c". */
  const listed = (parts: readonly string[]): string =>
    parts.length < 2
      ? parts.join("")
      : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1) ?? ""}`;
  /** A band's rule as a table cell: "No nil after the first return". */
  const named = (band: Band): string => `${band.rule.charAt(0).toUpperCase()}${band.rule.slice(1)}`;
  /** A band in a sentence of the caption: its firms, its returns and how many of them are nil. */
  const counted = (band: Band): string =>
    `${plural(band.firms, "firm")} with ${band.rule} (${plural(band.returns, "return")}, ${formatCount(band.nil)} nil)`;

  /**
   * What the table says around its rows, from the rows the chart draws. Above it: how a firm is put
   * in a band, and what was counted. Under it: the bands' sizes, first returns and doubled quarters.
   */
  const words = (grid: Grid): { caption: string[]; detail: string[] } => {
    const [least, some, most] = grid.bands;
    return {
      caption: [
        "A firm is in the third band if more than half of its returns are nil, else in the first if no return after its first is nil, else in the second; within a band firms are in order of first return.",
        `Of the ${formatCount(grid.returns)} returns, ${formatCount(grid.counts.clients)} name clients, ${formatCount(grid.counts.nil)} are nil (${formatPercent(grid.counts.nil / grid.returns)}) and ${formatCount(grid.counts.blank)} are blank: the return has neither clients nor the nil sentence. Left on is a ceasing day on or before ${formatDay(CRAWL_DAY)}, the day the register was read: ${plural(grid.left, "firm")} here.`,
      ],
      detail: [
        ...(least === undefined || some === undefined || most === undefined
          ? []
          : [
              `The bands hold ${counted(least)}, of which ${formatCount(least.neverNil)} have no nil return at all; ${counted(some)}; and ${counted(most)}, which is ${formatPercent(most.nil / grid.counts.nil)} of the ${formatCount(grid.counts.nil)} nil returns, and ${formatCount(most.onlyNil)} of them only ever filed nil.`,
            ]),
        `The nil share is ${formatPercent(grid.nilByYear.low.share)} (${String(grid.nilByYear.low.year)}) to ${formatPercent(grid.nilByYear.high.share)} (${String(grid.nilByYear.high.year)}) in every calendar year. ${formatCount(grid.first.nil)} of the ${formatCount(grid.rows.length)} first returns are nil (${formatPercent(grid.first.nil / grid.rows.length)}), against ${formatCount(grid.later.nil)} of the ${formatCount(grid.later.returns)} later ones (${formatPercent(grid.later.nil / grid.later.returns)}); ${formatCount(grid.first.before)} first returns are for the quarter before the firm registered, ${formatCount(grid.first.beforeNil)} of them nil.${
          grid.first.earlier.length === 0
            ? ""
            : ` ${plural(grid.first.earlier.length, "firm")} ${grid.first.earlier.length === 1 ? "shows" : "show"} a return for a quarter earlier still${grid.first.earlier.length > 4 ? "" : ` (${listed(grid.first.earlier)})`}; that return is taken as the firm's first, as the data holds it.`
        }`,
        `${formatCount(grid.twice)} firms show one quarter twice (a return joins its clients on the return number too): the cell takes the return that names clients, the longer list of two, and the strip and every count here take both.`,
      ],
    };
  };
</script>

<!-- The chart is 304 rows of 2 px with its bands and strip, or of 1 px on a narrow page. -->
<Frame
  kind="understanding"
  position={2}
  {title}
  {deck}
  {load}
  what="returns by firm and quarter"
  height="clamp(458px, calc((100vw - 700px) * 1000), 758px)"
  {note}
>
  {#snippet children(grid: Grid)}
    <Chart {grid} />
  {/snippet}
  {#snippet table(grid: Grid)}
    <TableView summary={plural(grid.rows.length, "firm")} {...words(grid)}>
      <thead>
        <tr>
          <th>Firm</th>
          <th class="text-left">Band</th>
          <th>First return</th>
          <th>Returns</th>
          <th>Nil</th>
          <th>Nil share</th>
          <th>Left on</th>
        </tr>
      </thead>
      <tbody>
        {#each grid.bands as band (band.id)}
          {#each grid.rows.slice(band.from, band.from + band.firms) as firm (firm.id)}
            <tr>
              <td>{firm.name}</td>
              <td class="text-left whitespace-nowrap">{named(band)}</td>
              <td>{formatQuarter(firm.first)}</td>
              <td>{formatCount(firm.returns)}</td>
              <td>{formatCount(firm.nil)}</td>
              <td>{formatPercent(firm.nil / firm.returns)}</td>
              <td>{firm.left === undefined ? "" : formatDay(firm.left)}</td>
            </tr>
          {/each}
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
