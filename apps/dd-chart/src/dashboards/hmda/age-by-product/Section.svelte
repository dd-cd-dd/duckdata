<script lang="ts">
  import { formatCompact, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { AGE_LABEL, PRODUCTS, loadAgeProduct, type AgeProduct } from "./load";
</script>

<Section
  title="The young borrow to buy a home, the old to borrow against one"
  deck={(data?: AgeProduct) =>
    `Loans made${data ? ` in ${String(data.year)}` : ""}, by the first applicant's age and what the loan is for, with the number of loans beneath.`}
  what="the latest year's loans and their applicants' ages"
  load={loadAgeProduct}
  height="h-[370px] sm:h-[430px]"
  summary={(data: AgeProduct) => `${String(data.bands.length)} age bands`}
>
  {#snippet controls()}
    <Key
      items={PRODUCTS.toReversed().map((p) => ({ label: p.label, colour: p.fill, gloss: p.gloss }))}
      mark="square"
      label="Products, top of the column first"
    />
  {/snippet}
  {#snippet children(data: AgeProduct)}<Chart {data} />{/snippet}
  {#snippet table(data: AgeProduct)}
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
  {/snippet}
</Section>
