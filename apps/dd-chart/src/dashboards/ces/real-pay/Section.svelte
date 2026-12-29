<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatChange, formatDollars, formatHours } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Main from "./Main.svelte";
  import { at, formatShare, index, loadRealPay, type RealPay } from "./model";
  import Sectors from "./Sectors.svelte";

  const load = loadRealPay();
  /** Each sector in the base year and the last, with its share of production jobs in each. */
  function moves(pay: RealPay) {
    return pay.sectors.flatMap((s) => {
      const [from, to] = [at(s, pay.base.year), at(s, pay.last.year)];
      return from === undefined || to === undefined
        ? []
        : [{ s, from, to, shareFrom: from.jobs / pay.base.jobs, shareTo: to.jobs / pay.last.jobs }];
    });
  }
</script>

<Frame
  title="Real hourly pay took until 2019 to pass its 1972 level"
  deck="Production and nonsupervisory workers in private industry, annual averages after inflation, with 1972 = 100."
  {load}
  what="yearly hours and earnings"
  height="380px"
>
  {#snippet children(pay: RealPay)}
    <Main {pay} />
    <h3 class="pt-4 text-sm font-semibold">By supersector</h3>
    <div
      class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
      role="group"
      aria-label="Key"
    >
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2.5 rounded-full border border-ink" style:background-color={ink.hollow}
        ></span>
        {pay.base.year}
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2.5 rounded-full" style:background-color={palette.categorical[0]}></span>
        {pay.last.year}
      </span>
      <span class="text-secondary">dot area: share of production jobs</span>
    </div>
    <Sectors {pay} />
  {/snippet}
  {#snippet table(pay: RealPay)}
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
