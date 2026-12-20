<script lang="ts">
  import {
    formatAmount,
    formatCompact,
    formatCount,
    formatDollars,
    formatPercent,
  } from "../format";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { FLOOR, KINDS, MIN_LOANS, loadCosts, nearest, type Costs } from "./load";

  let costs = $state.raw<Costs>();
  let failed = $state("");

  function takeaway(c: Costs): string {
    const conv = c.lines.get("conventional") ?? [];
    const [lo, hi] = [nearest(conv, 100_000), nearest(conv, 1_000_000)];
    if (lo === undefined || hi === undefined) return "";
    return `A conventional loan of about ${formatAmount(lo.amount)} cost a median ${formatDollars(lo.dollars.mid)} to close, ${formatPercent(lo.percent.mid, 2)} of the loan; one ten times the size cost ${formatDollars(hi.dollars.mid)}, ${formatPercent(hi.percent.mid, 2)}.`;
  }
</script>

<Section
  title="What closing costs: nearly a flat fee"
  deck="{costs
    ? `${String(costs.year)} first-lien`
    : 'First-lien'} home loans with a Closing Disclosure, by loan amount (log scale). Each line is the median of a loan type's total loan costs."
  start={() => {
    loadCosts().then(
      (c) => (costs = c),
      (error: unknown) =>
        (failed = `Could not read the loans and their closing costs: ${String(error)}`),
    );
  }}
>
  <p class="min-h-10 text-sm xl:min-h-5">{costs ? takeaway(costs) : ""}</p>
  {#if costs === undefined}
    <Pending
      height="h-[576px] min-[720px]:h-[340px]"
      label="Reading the latest year's originated loans and their closing costs (a join of two loan-level tables, about 130 MB)…"
      error={failed}
    />
  {:else}
    <Chart {costs} />
  {/if}
  {#snippet notes()}
    {#if costs !== undefined}
      {@const c = costs}
      {@const rows = c.all.filter((band) =>
        KINDS.some((k) => c.lines.get(k.key)?.some((b) => b.bin === band.bin)),
      )}
      <p class="text-sm text-secondary">
        In dollars, conventional and VA costs climb far slower than the loan (the dashed curve keeps
        the share a $100K loan pays), so as a share of the loan they fall away. FHA is the
        exception: its upfront insurance premium, 1.75% of the loan, is a closing cost, so its share
        levels off near 3%. Hover a panel for each type's middle half.
      </p>
      <p class="text-xs text-secondary">
        Total loan costs are what the borrower paid of the Closing Disclosure's lender, third-party
        and title charges (boxes A to C): not taxes, prepaid interest or escrow, nor what a seller
        paid. Loan amounts are filed to the nearest $10,000. Of {formatCompact(c.loans)} originated first-lien
        loans with a total, left out: {formatCompact(c.small)} under {formatAmount(FLOOR)},
        {formatCompact(c.usda)} USDA rural loans (too few for a line), {formatCount(c.oversized)} whose
        costs were filed as more than the loan, and any loan-amount band with under {formatCount(
          MIN_LOANS,
        )} loans of a type.
      </p>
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
