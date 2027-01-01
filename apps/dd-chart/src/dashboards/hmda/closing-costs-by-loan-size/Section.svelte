<script lang="ts">
  import { formatAmount, formatDollars, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadCosts, type Costs } from "./load";
</script>

<Section
  title="Closing costs weigh most on small loans"
  deck={(costs?: Costs) =>
    `Median borrower-paid loan costs of first-lien home loans${costs ? ` in ${String(costs.year)}` : ""}, by loan amount and type. FHA, VA and USDA costs include an upfront fee, 1.75% of the loan for FHA.`}
  what="the latest year's loans and their closing costs"
  load={loadCosts}
  height="h-[616px] min-[720px]:h-[360px]"
  summary={(costs: Costs) => `${String(costs.all.length)} loan-amount bands`}
>
  {#snippet children(costs: Costs)}<Chart {costs} />{/snippet}
  {#snippet table({ lines, all }: Costs)}
    {@const columns = [...lines, { label: "All loans", bands: all }]}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Loan amount</th>
        {#each columns as { label } (label)}
          <th class={TABLE.thNum}>{label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each all as band (band.bin)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{formatAmount(band.from)} to {formatAmount(band.to)}</td>
          {#each columns as { label, bands } (label)}
            {@const b = bands.find((c) => c.bin === band.bin)}
            <td class={TABLE.num}>
              {#if b}
                {formatDollars(b.dollars.mid)}
                <span class={TABLE.aside}>{formatPercent(b.percent.mid, 2)}</span>
              {:else}
                <span class={TABLE.aside}>–</span>
              {/if}
            </td>
          {/each}
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
