<script lang="ts">
  import { loadEachYear } from "../data";
  import { formatCompact, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { PURPOSES, loadOriginations, type Column } from "./load";
</script>

<Section
  title="Refinancing surged in 2020 and 2021, then collapsed"
  deck="Home loans made each year, by what they were for."
  what="each year's loans"
  load={(show: (columns: readonly Column[]) => void) => loadEachYear(loadOriginations, show)}
  height="h-[340px] sm:h-[400px]"
  summary={(columns: readonly Column[]) => `${String(columns.length)} years`}
>
  {#snippet controls()}
    <Key
      items={PURPOSES.toReversed().map((p) => ({ label: p.label, colour: p.fill, gloss: p.gloss }))}
      mark="square"
      label="Loan purposes, top of the stack first"
    />
  {/snippet}
  {#snippet children(columns: readonly Column[], reading: boolean)}<Chart
      {columns}
      waiting={reading}
    />{/snippet}
  {#snippet table(data: readonly Column[])}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Year</th>
        {#each PURPOSES as purpose (purpose.key)}
          <th class={TABLE.thNum} title={purpose.gloss}>{purpose.label}</th>
        {/each}
        <th class={TABLE.thNum}>Originated</th>
        <th class={TABLE.thNum}>All records</th>
      </tr>
    </thead>
    <tbody>
      {#each data.flatMap((c) => (c.data ? [{ ...c, o: c.data }] : [])) as { o, ...c } (c.year)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{c.year}</td>
          {#each PURPOSES as purpose, b (purpose.key)}
            {@const n = o.bands[b] ?? 0}
            <td class={TABLE.num}>
              {formatCompact(n)} <span class={TABLE.aside}>{formatPercent(n / o.total)}</span>
            </td>
          {/each}
          <td class={TABLE.num}>{formatCompact(o.total)}</td>
          <td class={TABLE.num}>{formatCompact(c.records)}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
