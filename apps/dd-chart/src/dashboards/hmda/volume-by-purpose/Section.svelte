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
  deck="Home loans and home-equity lines of credit made each year, by what they were for."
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
      {reading}
    />{/snippet}
  {#snippet table(columns: readonly Column[])}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Year</th>
        {#each PURPOSES as purpose (purpose.key)}
          <th class={TABLE.thNum} title={purpose.gloss}>{purpose.label}</th>
        {/each}
        <th class={TABLE.thNum}>Loans made</th>
        <th class={TABLE.thNum}>Records filed</th>
      </tr>
    </thead>
    <tbody>
      {#each columns as { year, records, data } (year)}
        {#if data}
          <tr class={TABLE.row}>
            <td class={TABLE.td}>{year}</td>
            {#each PURPOSES as { key } (key)}
              <td class={TABLE.num}>
                {formatCompact(data[key])}
                <span class={TABLE.aside}>{formatPercent(data[key] / data.total)}</span>
              </td>
            {/each}
            <td class={TABLE.num}>{formatCompact(data.total)}</td>
            <td class={TABLE.num}>{formatCompact(records)}</td>
          </tr>
        {/if}
      {/each}
    </tbody>
  {/snippet}
</Section>
