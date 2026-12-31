<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { loadEachYear, type YearOf } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatRate, loadSpread, type Spread } from "./load";
</script>

<Section
  title="Mortgage rates fell to 3% in 2021, then more than doubled"
  deck="Interest rates on 30-year mortgages. Each spike is one exact rate, as tall as its share of the year's loans; the bar beneath spans the middle half, the dot is the median."
  what="each year's 30-year rates"
  load={(show: (years: readonly YearOf<Spread>[]) => void) => loadEachYear(loadSpread, show)}
  height="h-[526px]"
  summary={(years: readonly YearOf<Spread>[]) => `${String(years.length)} years`}
>
  {#snippet controls()}
    <Key
      items={[
        { label: "On an eighth of a point (6.625%)", colour: palette.categorical[0] },
        {
          label: "Just under a half or whole point (6.49%, 5.99%)",
          colour: palette.categorical[1],
        },
        { label: "Anything else", colour: ink.axis },
      ]}
      mark="square"
      label="Spike colours"
    />
  {/snippet}
  {#snippet children(years: readonly YearOf<Spread>[], reading: boolean)}<Chart
      {years}
      {reading}
    />{/snippet}
  {#snippet table(data: readonly YearOf<Spread>[])}
    <thead>
      <tr class={TABLE.head}>
        {#each ["Year", "30-year loans", "25th", "Median", "75th", "Most common", "On an eighth", "Just under", "Off the axis"] as label, i (label)}
          <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each data.flatMap((y) => y.data ?? []) as s (s.year)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{s.year}</td>
          {#each [formatCount(s.loans), formatRate(s.q1), formatRate(s.median), formatRate(s.q3), `${formatRate(s.mode.milli)} (${formatPercent(s.mode.loans / s.loans, 1)})`, formatPercent(s.shares.eighth, 1), formatPercent(s.shares.under, 1), formatPercent(s.outside, 1)] as value, i (i)}
            <td class={TABLE.num}>{value}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
