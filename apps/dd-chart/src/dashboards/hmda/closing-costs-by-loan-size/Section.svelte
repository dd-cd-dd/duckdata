<script lang="ts">
  import { formatAmount, formatDollars, formatPercent } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { KINDS, loadCosts, type Costs } from "./load";

  let costs = $state.raw<Costs>();
  let failed = $state("");
</script>

<Section
  title="Closing costs weigh most on small loans"
  deck="Median total loan costs of first-lien home loans{costs
    ? ` in ${String(costs.year)}`
    : ''}, by loan amount and type: in dollars, and as a percent of the loan."
  start={() => {
    loadCosts().then(
      (c) => (costs = c),
      (error: unknown) =>
        (failed = `Could not read the loans and their closing costs: ${String(error)}`),
    );
  }}
>
  {#if costs === undefined}
    <Pending
      height="h-[616px] min-[720px]:h-[360px]"
      label="Reading the latest year's originated loans and their closing costs (a join of two loan-level tables, about 130 MB)…"
      error={failed}
    />
  {:else}
    <Chart {costs} />
  {/if}
  {#snippet table()}
    {#if costs !== undefined}
      {@const c = costs}
      {@const rows = c.all.filter((band) =>
        KINDS.some((k) => c.lines.get(k.key)?.some((b) => b.bin === band.bin)),
      )}
      <TableView summary="{rows.length} loan-amount bands">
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
          {#each rows as band (band.bin)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{formatAmount(band.from)} to {formatAmount(band.to)}</td>
              {#each [...KINDS.map((k) => c.lines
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
      </TableView>
    {/if}
  {/snippet}
</Section>
