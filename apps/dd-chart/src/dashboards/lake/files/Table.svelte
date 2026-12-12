<script lang="ts">
  import { focus } from "../focus.svelte";
  import { formatBytes, formatCount } from "../format";
  import Swatch from "../Swatch.svelte";
  import { TABLE } from "../ui";
  import {
    formatMedian,
    formatSpread,
    formatValue,
    type Row,
    type Variable,
    type View,
  } from "./model";

  // The keyboard and screen-reader path to every number the tooltip shows; a row's name does what
  // a click on its chart row does. `selected` is the focused node's id.
  let { view, variable, selected }: { view: View; variable: Variable; selected: string } = $props();

  // A folded row pools unrelated small tables: its percentiles describe no one table.
  const pct = (row: Row, v: number) => (row.kind === "small" ? "—" : formatValue(variable, v));
</script>

<table class={TABLE.table}>
  <thead>
    <tr class={TABLE.head}>
      <th class={TABLE.th}>Row</th>
      <th class={TABLE.thNum}>Tables</th>
      <th class={TABLE.thNum}>Files</th>
      <th class={TABLE.thNum}>On disk</th>
      <th class={TABLE.thNum}>Min</th>
      <th class={TABLE.thNum}>p10</th>
      <th class={TABLE.thNum}>Median</th>
      <th class={TABLE.thNum}>p90</th>
      <th class={TABLE.thNum}>Max</th>
      <th class={TABLE.thNum}>p90 ÷ p10</th>
    </tr>
  </thead>
  <tbody>
    {#each view.rows as row (row.key)}
      {@const on = row.key === selected}
      <tr class={[TABLE.row, on ? "bg-[#ececec] font-medium" : "hover:bg-[#f5f5f5]"]}>
        <th scope="row" class={[TABLE.td, "text-left font-normal"]}>
          <button
            type="button"
            class="inline-flex cursor-pointer items-center gap-2 text-left font-mono hover:underline"
            title={row.hint}
            aria-current={on ? "true" : undefined}
            onclick={() => {
              focus.set(row.target);
            }}
          >
            <Swatch paint={row.paint} />
            {row.title}
          </button>
        </th>
        <td class={TABLE.num}>{formatCount(row.tables)}</td>
        <td class={TABLE.num}>{formatCount(row.placed.length)}</td>
        <td class={TABLE.num}>{formatBytes(row.stats.bytes)}</td>
        <td class={TABLE.num}>{formatValue(variable, row.stats.min)}</td>
        <td class={TABLE.num}>{pct(row, row.stats.p10)}</td>
        <td class={TABLE.num}>{formatMedian(variable, row)}</td>
        <td class={TABLE.num}>{pct(row, row.stats.p90)}</td>
        <td class={TABLE.num}>{formatValue(variable, row.stats.max)}</td>
        <td class={TABLE.num}>{formatSpread(row)}</td>
      </tr>
    {/each}
  </tbody>
</table>
