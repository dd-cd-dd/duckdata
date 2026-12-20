<script lang="ts">
  import { formatAmount, formatChange, formatCount } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadComparison, type Comparison } from "./load";

  let comparison = $state.raw<Comparison>();
  let failed = $state("");
</script>

<Section
  title="The dearer a state's homes, the more its mortgage activity fell"
  deck="Change in each state's HMDA records, applications and purchased loans alike{comparison
    ? `, from ${String(comparison.from)} to ${String(comparison.to)}`
    : ''}, against its median home value at the start."
  start={() => {
    loadComparison().then(
      (c) => (comparison = c),
      (error: unknown) => (failed = `Could not read the properties table: ${String(error)}`),
    );
  }}
>
  {#if comparison === undefined}
    <Pending
      height="h-[420px] sm:h-[500px]"
      label="Reading the state and home value of every record of the first and the latest year, two columns of about 20 MB a year…"
      error={failed}
    />
  {:else}
    <Chart {comparison} />
  {/if}
  {#snippet table()}
    {#if comparison !== undefined}
      {@const c = comparison}
      {@const [from, to] = [c.from, c.to]}
      <TableView summary="{c.states.length} areas">
        <thead>
          <tr class={TABLE.head}>
            {#each ["State", `Value ${String(from)}`, `Value ${String(to)}`, "Value change", `Records ${String(from)}`, `Records ${String(to)}`, "Records change"] as label, i (label)}
              <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each c.states.toSorted((a, b) => a.change - b.change) as s (s.code)}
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
      </TableView>
    {/if}
  {/snippet}
</Section>
