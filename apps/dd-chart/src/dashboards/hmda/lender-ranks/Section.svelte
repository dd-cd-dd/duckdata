<script lang="ts">
  import { ink, labelInk, palette } from "../../../palette";
  import { AGENCIES, LENDER_KEY } from "../data";
  import { formatCount } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { TOP, formatShare, loadRanks, type Ranks } from "./load";

  /**
   * The latest year's records by the size of the lender that filed them: three ordered classes, on
   * the ramp of the filings chart's size bands, where the darker is the bigger.
   */
  function skew(end: Ranks["years"][number]) {
    return [
      {
        label: `Top ${String(TOP)}`,
        records: end.top10,
        fill: palette.sequential.discrete(5),
      },
      {
        label: "Next 90",
        records: end.top100 - end.top10,
        fill: palette.sequential.discrete(3),
      },
      {
        label: `Other ${formatCount(end.filers - 100)}`,
        records: end.records - end.top100,
        fill: palette.sequential.discrete(1),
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
  title="Non-bank lenders have overtaken the banks"
  deck="Rank by HMDA records filed, for every lender ever in a year's top {TOP}. In colour, the five biggest of the first year and of the latest."
  what="every lender's records by year"
  load={loadRanks}
  height="h-[400px] sm:h-[470px]"
  summary={(ranks: Ranks) => `${String(ranks.lenders.length)} lenders`}
>
  {#snippet controls()}
    <Key
      items={[
        ...LENDER_KEY,
        { label: `Others ever in a year's top ${String(TOP)}`, colour: ink.axis },
      ]}
      mark="line"
      label="Line colours"
    />
  {/snippet}
  {#snippet children(ranks: Ranks)}{@const end = ranks.years.at(-1)}
    <Chart {ranks} />
    {#if end}
      {@const parts = skew(end)}
      <div class="font-chart space-y-1">
        <p class="axis-title">Share of {end.year}'s records, by size of lender</p>
        <div
          class="flex h-7.5 gap-px"
          role="img"
          aria-label={parts
            .map((p) => `${p.label} lenders: ${formatShare(p.records / end.records)}`)
            .join("; ")}
        >
          {#each parts as p (p.label)}
            <div
              class="flex items-center gap-1.5 mark-label overflow-hidden px-2 whitespace-nowrap"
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
  {/snippet}
  {#snippet table(data: Ranks)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Lender</th>
        <th class={TABLE.th}>Supervisor</th>
        {#each data.years as y (y.year)}
          <th class={TABLE.thNum}>{y.year}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each data.lenders as lender (lender.lei)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{lender.label}</td>
          <td class={TABLE.td}>{AGENCIES[lender.latest.agency]}</td>
          {#each data.years as y (y.year)}
            {@const f = lender.filings.find((g) => g.year === y.year)}
            <td class={TABLE.num} title={f ? `${formatCount(f.records)} records` : "did not file"}
              >{f ? f.rank : "–"}</td
            >
          {/each}
        </tr>
      {/each}
      {#each YEAR_ROWS as row (row.label)}
        <tr class="{TABLE.row} {TABLE.aside}">
          <td class={TABLE.td} colspan="2">{row.label}</td>
          {#each data.years as y (y.year)}
            <td class={TABLE.num}>{row.value(y)}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
