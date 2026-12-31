<script lang="ts">
  import { formatAmount, formatChange, formatCount } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadComparison, type Comparison } from "./load";
</script>

<Section
  title="Mortgage activity has held up better in states with cheaper homes"
  deck={(data?: Comparison) =>
    `Change in each state's HMDA records (applications and purchased loans)${data ? `, ${String(data.from)} to ${String(data.to)}` : ""}, against their median property value at the start. Line: straight-line fit, each state weighted equally.`}
  what="the state and property value of every record of the first and the latest year"
  load={loadComparison}
  height="h-[420px] sm:h-[500px]"
  summary={(data: Comparison) => `${String(data.states.length)} areas`}
>
  {#snippet children(comparison: Comparison)}<Chart {comparison} />{/snippet}
  {#snippet table(data: Comparison)}
    <thead>
      <tr class={TABLE.head}>
        {#each ["State", `Median value ${String(data.from)}`, `Median value ${String(data.to)}`, "Value change", `Records ${String(data.from)}`, `Records ${String(data.to)}`, "Records change"] as label, i (label)}
          <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each data.states.toSorted((a, b) => a.change - b.change) as s (s.code)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{s.name}</td>
          <td class={TABLE.num}>{formatAmount(s.from_value)}</td>
          <td class={TABLE.num}>{formatAmount(s.to_value)}</td>
          <td class={TABLE.num}>{formatChange(s.to_value / s.from_value - 1)}</td>
          <td class={TABLE.num}>{formatCount(s.from_records)}</td>
          <td class={TABLE.num}>{formatCount(s.to_records)}</td>
          <td class={TABLE.num}>{formatChange(s.change)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
