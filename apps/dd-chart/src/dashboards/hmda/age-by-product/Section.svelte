<script lang="ts">
  import { formatCompact, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { AGE_LABEL, PRODUCTS, loadAgeProduct, type AgeProduct } from "./load";

  let data = $state.raw<AgeProduct>();
  let failed = $state("");
</script>

<Section
  title="The young borrow to buy a home, the old to borrow against one"
  deck="Loans made{data
    ? ` in ${String(data.year)}`
    : ''}, by the first applicant's age and what the loan is for, with the number of loans beneath."
  start={() => {
    loadAgeProduct().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the loans and applicants: ${String(error)}`),
    );
  }}
>
  <Key
    items={PRODUCTS.toReversed().map((p) => ({ label: p.label, colour: p.fill, gloss: p.gloss }))}
    mark="square"
    label="Products, top of the column first"
  />
  {#if data === undefined}
    <Pending
      height="h-[370px] sm:h-[430px]"
      label="Reading the latest year's originated loans and their applicants' ages (a join of two loan-level tables, about 120 MB)…"
      error={failed}
    />
  {:else}
    <Chart {data} />
  {/if}
  {#snippet table()}
    {#if data !== undefined}
      <TableView summary="{data.bands.length} age bands">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>First applicant's age</th>
            {#each PRODUCTS as product (product.key)}
              <th class={TABLE.thNum} title={product.gloss}>{product.label}</th>
            {/each}
            <th class={TABLE.thNum}>Originated</th>
          </tr>
        </thead>
        <tbody>
          {#each data.bands as band (band.age)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{AGE_LABEL[band.age]}</td>
              {#each PRODUCTS as product, p (product.key)}
                {@const n = band.counts[p] ?? 0}
                <td class={TABLE.num}>
                  {formatCompact(n)}
                  <span class={TABLE.aside}>{formatPercent(n / band.total)}</span>
                </td>
              {/each}
              <td class={TABLE.num}>{formatCompact(band.total)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
