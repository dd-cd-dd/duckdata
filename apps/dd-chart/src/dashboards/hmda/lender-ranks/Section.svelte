<script lang="ts">
  import { ink, labelInk, palette } from "../../../palette";
  import { AGENCIES, LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCount, ordinal } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { FIVE, TOP, formatShare, loadRanks, type Ranks } from "./load";

  let ranks = $state.raw<Ranks>();
  let failed = $state("");

  const WORDS = ["none", "one", "two", "three", "four", "all five"];

  function takeaway(r: Ranks): string {
    const [start, end] = [r.years[0], r.years.at(-1)];
    if (start === undefined || end === undefined) return "";
    const top = (year: number) =>
      r.lenders
        .flatMap((l) =>
          l.filings.filter((f) => f.year === year && f.rank <= FIVE).map((f) => ({ l, f })),
        )
        .toSorted((a, b) => a.f.rank - b.f.rank);
    const [then, now] = [top(start.year), top(end.year)];
    const banks = then.filter(({ l }) => l.kind === "bank").length;
    const others = now.filter(({ l }) => l.kind === "nonbank").length;
    const was = then[0]?.l;
    const fell = was?.filings.find((f) => f.year === end.year);
    return `In ${String(start.year)} ${WORDS[banks] ?? String(banks)} of the five biggest filers were banks, led by ${was?.label ?? ""}; in ${String(end.year)} ${WORDS[others] ?? String(others)} were non-bank lenders, led by ${now[0]?.l.label ?? ""}${was && was !== now[0]?.l ? `, and ${was.label} ${fell ? `was ${ordinal(fell.rank)}` : "no longer filed"}` : ""}.`;
  }

  /**
   * The latest year's records by the size of the lender that filed them: three ordered classes, on
   * the ramp of the filings chart's size bands, where the lighter is the bigger.
   */
  function skew(end: Ranks["years"][number]) {
    return [
      {
        label: `Top ${String(TOP)}`,
        records: end.top10,
        fill: palette.sequential.continuous(10),
      },
      {
        label: "Next 90",
        records: end.top100 - end.top10,
        fill: palette.sequential.continuous(6.4),
      },
      {
        label: `Other ${formatCount(end.filers - 100)}`,
        records: end.records - end.top100,
        fill: palette.sequential.continuous(2.8),
      },
    ];
  }

  const YEAR_ROWS = [
    { label: "Filers", value: (y: Ranks["years"][number]) => formatCount(y.filers) },
    {
      label: "Top 10 share",
      value: (y: Ranks["years"][number]) => formatShare(y.top10 / y.records),
    },
    {
      label: "Top 100 share",
      value: (y: Ranks["years"][number]) => formatShare(y.top100 / y.records),
    },
    {
      label: "Median filer's records",
      value: (y: Ranks["years"][number]) => formatCount(y.median),
    },
  ];
</script>

<Section
  title="Who files: non-bank lenders overtake the banks"
  deck="Each line is a lender that was ever in a year's top {TOP} by records filed, at its rank each year on a log scale, named as it last filed. The five biggest of the first year and of the latest are in colour."
  start={() => {
    loadRanks().then(
      (r) => (ranks = r),
      (error: unknown) => (failed = `Could not read the filers table: ${String(error)}`),
    );
  }}
>
  <p class="min-h-10 text-sm xl:min-h-5">{ranks ? takeaway(ranks) : ""}</p>
  <Key
    items={[
      // A credit union outside both top fives is in colour only when picked: its tooltip names the type.
      ...LENDER_KIND_ORDER.filter(
        (k) => k !== "credit_union" || ranks?.lenders.some((l) => l.lead && l.kind === k),
      ).map((k) => ({ label: LENDER_KINDS[k].plural, colour: LENDER_KINDS[k].fill })),
      { label: `Others ever in a year's top ${String(TOP)}`, colour: ink.axis },
    ]}
    mark="line"
    label="Line colours"
  />
  {#if ranks === undefined}
    <Pending
      height="h-[400px] sm:h-[470px]"
      label="Reading the filers table (39K rows, 2 MB)…"
      error={failed}
    />
  {:else}
    {@const end = ranks.years.at(-1)}
    <Chart {ranks} />
    {#if end}
      {@const parts = skew(end)}
      <div class="font-chart space-y-1">
        <p class="text-xs text-secondary">
          All {formatCount(end.records)} records filed for {end.year}, by the size of the lender
        </p>
        <div
          class="on-black flex h-7.5 gap-px rounded-none p-px"
          role="img"
          aria-label={parts
            .map((p) => `${p.label} lenders: ${formatShare(p.records / end.records)}`)
            .join("; ")}
        >
          {#each parts as p (p.label)}
            <div
              class="flex items-center gap-1.5 overflow-hidden px-2 text-xs whitespace-nowrap"
              style:width="{(p.records / end.records) * 100}%"
              style:background-color={p.fill}
              style:color={labelInk(p.fill)}
              title="{p.label} lenders: {formatCount(p.records)} records"
            >
              <span class="font-semibold tabular-nums">{formatShare(p.records / end.records)}</span>
              <span>{p.label}<span class="max-sm:hidden">&nbsp;lenders</span></span>
            </div>
          {/each}
        </div>
      </div>
    {/if}
  {/if}
  {#snippet notes()}
    {#if ranks !== undefined}
      {@const end = ranks.years.at(-1)}
      {@const largest = ranks.lenders.flatMap((l) =>
        l.filings.filter((f) => f.year === end?.year && f.rank === 1),
      )[0]}
      {#if end}
        <p class="text-sm text-secondary">
          Below the top, the market is a long tail: the median lender filed {formatCount(
            end.median,
          )}
          records for {end.year}, the largest {formatCount(largest?.records ?? 0)}. Hover a line, or
          focus the chart and use the arrow keys, for a lender's rank and records in any year.
        </p>
      {/if}
      <p class="text-xs text-secondary">
        Records are lar_count, every application, denial, withdrawal and purchased loan a lender
        filed: filing volume, not lending. Lenders are kept apart by LEI, since names change (Rocket
        Mortgage filed as Quicken Loans to 2020). Colour follows the latest name: "Bank" or "Credit
        Union" in it, or neither. The supervisor is not the lender's type: the CFPB supervises the
        biggest banks and some big non-banks alike. The count of filers moves with HMDA's reporting
        threshold, not the market.
      </p>
      <TableView summary="{ranks.lenders.length} lenders">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Lender</th>
            <th class={TABLE.th}>Supervisor</th>
            {#each ranks.years as y (y.year)}
              <th class={TABLE.thNum}>{y.year}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each ranks.lenders as lender (lender.lei)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{lender.label}</td>
              <td class={TABLE.td}>{AGENCIES[lender.latest.agency]}</td>
              {#each ranks.years as y (y.year)}
                {@const f = lender.filings.find((g) => g.year === y.year)}
                <td
                  class={TABLE.num}
                  title={f ? `${formatCount(f.records)} records` : "did not file"}
                  >{f ? f.rank : "–"}</td
                >
              {/each}
            </tr>
          {/each}
          {#each YEAR_ROWS as row (row.label)}
            <tr class="{TABLE.row} {TABLE.aside}">
              <td class={TABLE.td} colspan="2">{row.label}</td>
              {#each ranks.years as y (y.year)}
                <td class={TABLE.num}>{row.value(y)}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
