<script lang="ts">
  import { formatAmount, formatDollars, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { KINDS, loadCosts, type Costs } from "./load";

  /** The loan-amount bands some type draws. */
  const drawn = (costs: Costs) =>
    costs.all.filter((band) =>
      KINDS.some((k) => costs.lines.get(k.key)?.some((b) => b.bin === band.bin)),
    );
</script>

<Section
  title="Closing costs weigh most on small loans"
  deck={(costs?: Costs) =>
    `Median total loan costs of first-lien home loans${costs ? ` in ${String(costs.year)}` : ""}, by loan amount and type: in dollars, and as a percent of the loan.`}
  what="the latest year's loans and their closing costs"
  load={loadCosts}
  height="h-[616px] min-[720px]:h-[360px]"
  summary={(costs: Costs) => `${String(drawn(costs).length)} loan-amount bands`}
>
  {#snippet children(costs: Costs)}<Chart {costs} />{/snippet}
  {#snippet table(data: Costs)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>Loan amount</th>
        {#each KINDS as k (k.key)}
          <th class={TABLE.thNum} title={k.gloss}>{k.label}</th>
        {/each}
        <th class={TABLE.thNum}>All loans</th>
      </tr>
    </thead>
    <tbody>
      {#each drawn(data) as band (band.bin)}
        <tr class={TABLE.row}>
          <td class={TABLE.td}>{formatAmount(band.from)} to {formatAmount(band.to)}</td>
          {#each [...KINDS.map((k) => data.lines
                .get(k.key)
                ?.find((b) => b.bin === band.bin)), band] as b, i (i)}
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
