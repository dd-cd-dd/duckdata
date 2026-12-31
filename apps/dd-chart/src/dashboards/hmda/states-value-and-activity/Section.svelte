<script lang="ts">
  import { formatAmount, formatChange, formatCount } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadComparison, type Comparison } from "./load";
</script>

<Section
  title="The dearer a state's homes, the more its mortgage activity fell"
  deck={(data?: Comparison) =>
    `Change in each state's HMDA records, applications and purchased loans alike${data ? `, from ${String(data.from)} to ${String(data.to)}` : ""}, against its median home value at the start.`}
  what="the state and home value of every record of the first and the latest year"
  load={loadComparison}
  height="h-[420px] sm:h-[500px]"
  summary={(data: Comparison) => `${String(data.states.length)} areas`}
>
  {#snippet children(comparison: Comparison)}<Chart {comparison} />{/snippet}
  {#snippet table(data: Comparison)}
    <thead>
      <tr class={TABLE.head}>
        {#each ["State", `Value ${String(data.from)}`, `Value ${String(data.to)}`, "Value change", `Records ${String(data.from)}`, `Records ${String(data.to)}`, "Records change"] as label, i (label)}
          <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each data.states.toSorted((a, b) => a.change - b.change) as s (s.code)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{s.name}</td>
          <td class={TABLE.num}>{formatAmount(s.from.value)}</td>
          <td class={TABLE.num}>{formatAmount(s.to.value)}</td>
          <td class={TABLE.num}>{formatChange(s.valueChange)}</td>
          <td class={TABLE.num}>{formatCount(s.from.records)}</td>
          <td class={TABLE.num}>{formatCount(s.to.records)}</td>
          <td class={TABLE.num}>{formatChange(s.change)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
