<script lang="ts">
  import { ink, labelInk, palette } from "../../../palette";
  import { AGENCIES, LENDER_KEY, LENDER_KINDS, type Year } from "../data";
  import { formatCount } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { TOP, formatShare, loadRanks, type Ranks } from "./load";

  /**
   * The latest year's records by the size of the lender that filed them, on the ramp of the filings
   * chart's size bands, where the darker is the bigger.
   */
  const skew = ({ filers, records, top10, top100 }: Year) => [
    { label: "Top 10", records: top10, fill: palette.sequential.discrete(5) },
    { label: "Next 90", records: top100 - top10, fill: palette.sequential.discrete(3) },
    {
      label: `Other ${formatCount(filers - 100)}`,
      records: records - top100,
      fill: palette.sequential.discrete(1),
    },
  ];

  const YEAR_ROWS = [
    { label: "Filers", value: (y: Year) => formatCount(y.filers) },
    { label: "Top 10 share", value: (y: Year) => formatShare(y.top10 / y.records) },
    { label: "Top 100 share", value: (y: Year) => formatShare(y.top100 / y.records) },
    { label: "Median filer's records", value: (y: Year) => formatCount(y.median) },
  ];
</script>

<Section
  title="Non-bank lenders took the top places from the banks"
  deck="Every lender ever in a year's top {TOP} by records filed. In colour, the top five of the first or latest year."
  what="every lender's records by year"
  load={loadRanks}
  height="h-[400px] sm:h-[470px]"
  summary={(ranks: Ranks) => `${String(ranks.lenders.length)} lenders`}
>
  {#snippet children(ranks: Ranks)}{@const end = ranks.years.at(-1)}
    {@const leads = ranks.lenders
      .filter((l) => l.lead)
      .map((l) => LENDER_KINDS[l.latest.kind].fill)}
    <Key
      items={[
        ...LENDER_KEY.filter((k) => leads.includes(k.colour)),
        { label: `Others ever in a year's top ${String(TOP)}`, colour: ink.axis },
      ]}
      mark="line"
      label="Line colours"
    />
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
        <th class={TABLE.th}>Type</th>
        <th class={TABLE.th}>Supervisor</th>
        {#each data.years as y (y.year)}
          <th class={TABLE.thNum}>{y.year}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each data.lenders as lender (lender.lei)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{lender.latest.name}</td>
          <td class={TABLE.td}>{LENDER_KINDS[lender.latest.kind].label}</td>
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
          <td class={TABLE.td} colspan="3">{row.label}</td>
          {#each data.years as y (y.year)}
            <td class={TABLE.num}>{row.value(y)}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
