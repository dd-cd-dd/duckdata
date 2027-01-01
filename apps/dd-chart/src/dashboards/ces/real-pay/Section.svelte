<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatDollars } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Main from "./Main.svelte";
  import { loadRealPay, type RealPay } from "./model";
  import Sectors from "./Sectors.svelte";

  const load = loadRealPay();
</script>

<Frame
  title="Real hourly pay took until 2019 to pass its 1972 level"
  deck="Production and nonsupervisory workers in private industry, annual averages, adjusted for inflation."
  {load}
  what="yearly hours and earnings"
  height="960px"
>
  {#snippet children(pay: RealPay)}
    <Main {pay} />
    <h3 class="pt-4 text-sm font-semibold">Real weekly pay by supersector</h3>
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
  {#snippet table({ base, last, years, moves }: RealPay)}
    <TableView
      summary="{moves.length - 1} supersectors and total private, {base.year} → {last.year}"
      columns={[
        "Supersector",
        "Weekly pay, 1982–84 $",
        "Hourly pay, 1982–84 $",
        "Weekly hours",
        "Share of production jobs",
      ]}
      rows={moves.map((m) => ({
        key: m.code,
        strong: m.total,
        cells: [m.name, ...m.facts.map((f) => f.value)],
      }))}
    />
    <TableView
      summary="total private, {years.length} years"
      columns={[
        "Year",
        "Hourly, 1982–84 $",
        "Hourly, current $",
        "Weekly hours",
        "Weekly, 1982–84 $",
        `Weekly, ${String(base.year)} = 100`,
      ]}
      rows={years.toReversed().map((y) => ({
        key: String(y.year),
        cells: [
          String(y.year),
          formatDollars(y.productionRealHourly),
          formatDollars(y.productionHourly),
          y.productionHours.toFixed(1),
          formatDollars(y.productionRealWeekly, false),
          ((100 * y.productionRealWeekly) / base.productionRealWeekly).toFixed(1),
        ],
      }))}
    />
  {/snippet}
</Frame>
