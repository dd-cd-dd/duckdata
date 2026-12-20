<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatChange, formatDollars, formatHours } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Main from "./Main.svelte";
  import { at, formatMoreLess, formatShare, index, loadRealPay, type RealPay } from "./model";
  import Sectors from "./Sectors.svelte";

  const load = loadRealPay();
  // The title and deck name the first and the peak year once the data has said which they are.
  let span = $state.raw<{ readonly first: number; readonly base: number }>();
  load.then(
    (pay) => (span = { first: pay.first.year, base: pay.base.year }),
    () => (span = undefined),
  );

  function takeaway(pay: RealPay): string {
    const { base, last } = pay;
    return `After inflation, production and nonsupervisory workers were paid ${formatMoreLess(last.hourly, base.hourly)} an hour in ${String(last.year)} than in ${String(base.year)}, but ${formatMoreLess(last.weekly, base.weekly)} a week: the average week shrank from ${String(base.hours)} to ${String(last.hours)} hours. Before inflation, the hourly rate went from ${formatDollars(pay.first.nominal)} in ${String(pay.first.year)} to ${formatDollars(last.nominal)}.`;
  }

  /** Each sector in the base year and the last, with its share of production jobs in each. */
  function moves(pay: RealPay) {
    return pay.sectors.flatMap((s) => {
      const [from, to] = [at(s, pay.base.year), at(s, pay.last.year)];
      return from === undefined || to === undefined
        ? []
        : [{ s, from, to, shareFrom: from.jobs / pay.base.jobs, shareTo: to.jobs / pay.last.jobs }];
    });
  }

  /**
   * How many sectors gained, what the last year's week would pay had every sector kept its
   * base-year share of production jobs, and the two sectors whose share moved most.
   */
  function sectorLines(pay: RealPay): { lead: string; shift: string } {
    const { base, last } = pay;
    const all = moves(pay);
    const above = all.filter((m) => m.to.weekly > m.from.weekly).length;
    const weight = all.reduce((sum, m) => sum + m.shareFrom, 0);
    const fixedMix = all.reduce((sum, m) => sum + m.shareFrom * m.to.weekly, 0) / weight;
    const byShift = all.toSorted((a, b) => a.shareTo - a.shareFrom - (b.shareTo - b.shareFrom));
    const [fell, rose] = [byShift[0], byShift.at(-1)];
    const share = (m: { shareFrom: number; shareTo: number }) =>
      `${formatShare(m.shareFrom)} to ${formatShare(m.shareTo)}`;
    return {
      lead: `${String(above)} of ${String(all.length)} supersectors pay a fuller real week than in ${String(base.year)}, yet the total does not. Had each kept its ${String(base.year)} share of jobs, the ${String(last.year)} week would pay ${formatMoreLess(fixedMix, base.weekly)} than in ${String(base.year)}, not ${formatMoreLess(last.weekly, base.weekly)}.`,
      shift:
        fell === undefined || rose === undefined
          ? ""
          : ` The largest shifts: ${fell.s.name.toLowerCase()} went from ${share(fell)} of production jobs and ${rose.s.name.toLowerCase()} from ${share(rose)}.`,
    };
  }
</script>

<Frame
  title={span === undefined
    ? "Real pay: the peak and the shrinking week"
    : `Real pay since ${String(span.first)}: the ${String(span.base)} peak and the shrinking week`}
  deck="Production and nonsupervisory employees in private industry (about four in five private jobs), yearly averages after inflation, as indexes with {span?.base ??
    'the peak year'} = 100, the year their real weekly pay peaked."
  {load}
  what="yearly hours and earnings"
  height="380px"
  {takeaway}
>
  {#snippet children(pay: RealPay)}
    <Main {pay} />
    <h3 class="pt-4 text-sm font-semibold">
      By supersector: real weekly pay, {pay.base.year} to {pay.last.year}
    </h3>
    <p class="text-sm">{sectorLines(pay).lead}</p>
    <div
      class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
      role="group"
      aria-label="Key"
    >
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2.5 rounded-full border border-ink" style:background-color={ink.light}
        ></span>
        {pay.base.year}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span
          class="size-2.5 rounded-full border border-ink"
          style:background-color={palette.categorical[0]}
        ></span>
        {pay.last.year}
      </span>
      <span class="text-secondary">dot area: share of production jobs</span>
      <span class="text-secondary">100 = total private's {pay.base.year} week</span>
    </div>
    <Sectors {pay} />
  {/snippet}
  {#snippet notes(pay: RealPay)}
    <p class="text-sm text-secondary">
      Supersectors run from the largest gain to the largest loss.{sectorLines(pay).shift}
    </p>
    <p class="text-xs text-secondary">
      Annual averages, deflated by the CPI-W into 1982–84 dollars. Average earnings are payroll
      divided by hours, not a wage rate, so they move with the mix of workers: 2020 jumps because
      low-paid jobs vanished.
      {#if pay.last.omitOctober}{pay.last.year} averages eleven months: October {pay.last.year} was not
        collected.{/if}
    </p>
    <TableView
      summary="{pay.sectors.length} supersectors"
      columns={[
        "Supersector",
        `Weekly ${String(pay.base.year)}, 1982–84 $`,
        `Weekly ${String(pay.last.year)}, 1982–84 $`,
        "Change",
        `Hours ${String(pay.base.year)} → ${String(pay.last.year)}`,
        `Share of jobs ${String(pay.base.year)} → ${String(pay.last.year)}`,
      ]}
      rows={moves(pay).map((m) => ({
        key: m.s.code,
        cells: [
          m.s.name,
          formatDollars(m.from.weekly, false),
          formatDollars(m.to.weekly, false),
          formatChange(m.to.weekly / m.from.weekly - 1, 0),
          `${String(m.from.hours)} → ${String(m.to.hours)}`,
          `${formatShare(m.shareFrom)} → ${formatShare(m.shareTo)}`,
        ],
      }))}
    />
    <TableView
      summary="total private, {pay.total.years.length} years"
      columns={[
        "Year",
        "Hourly, 1982–84 $",
        "Hourly, current $",
        "Weekly hours",
        "Weekly, 1982–84 $",
        `Weekly, ${String(pay.base.year)} = 100`,
      ]}
      rows={pay.total.years.map((y) => ({
        key: String(y.year),
        cells: [
          String(y.year),
          formatDollars(y.hourly),
          formatDollars(y.nominal),
          formatHours(y.hours),
          formatDollars(y.weekly, false),
          index(y.weekly, pay.base.weekly).toFixed(1),
        ],
      }))}
    />
  {/snippet}
</Frame>
