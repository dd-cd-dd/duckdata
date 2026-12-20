<script lang="ts">
  import { formatPercent } from "../format";
  import { COLORS, GROUPS, NAMES, yearLabel, type Year } from "./load";

  // The tooltip body both charts show for a year: each group's two rates, averaged over the year.
  let { year }: { year: Year } = $props();
</script>

<p class="font-chart font-semibold">{yearLabel(year)}</p>
<table class="font-chart mt-1 tabular-nums">
  <thead>
    <tr class="text-secondary">
      <th></th>
      <th class="pl-3 text-right font-normal">Delinquent</th>
      <th class="pl-3 text-right font-normal">Charged off</th>
    </tr>
  </thead>
  <tbody>
    {#each GROUPS as g (g)}
      <tr>
        <td class="whitespace-nowrap"
          ><span
            class="mr-1.5 inline-block size-2.5 rounded-full border border-ink align-middle"
            style:background={COLORS[g]}
          ></span>{NAMES[g]}</td
        >
        <td class="pl-3 text-right">{formatPercent(year[g].delinquency)}</td>
        <td class="pl-3 text-right">{formatPercent(year[g].chargeOff)}</td>
      </tr>
    {/each}
  </tbody>
</table>
