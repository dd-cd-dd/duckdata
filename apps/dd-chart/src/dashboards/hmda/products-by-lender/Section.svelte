<script lang="ts">
  import { LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCount, formatPercent } from "../format";
  import RadioGroup from "../RadioGroup.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadProducts } from "./load";
  import { count, CUTS, DIMS, type Products } from "./model";

  let label = $state(CUTS[0].label);
  const cut = $derived(CUTS.find((c) => c.label === label) ?? CUTS[0]);
  const [a, b] = $derived(cut.dims);

  /** Each pair of the cut's values with loans, in the order the chart stacks them. */
  const paths = ({ cells }: Products) =>
    Object.entries(DIMS[a].values).flatMap(([i, va]) =>
      Object.entries(DIMS[b].values)
        .map(([j, vb]) => ({
          label: `${va.label} · ${vb.label}`,
          gloss: `${va.label}: ${va.gloss}. ${vb.label}: ${vb.gloss}.`,
          ...count(cells.filter((c) => c[a] === i && c[b] === j)),
        }))
        .filter((p) => p.loans > 0),
    );
</script>

<Section
  title="Banks and non-bank lenders make different kinds of loan"
  deck={(data?: Products) =>
    `Loans made in ${data ? String(data.year) : "the latest year"}, by lender type and two features of the loan. Width is the number of loans; hatching is what the lender did not have to report.`}
  what="the latest year's loans and who made them"
  load={loadProducts}
  height="h-[420px] sm:h-[480px]"
  summary={(data: Products) => `${String(paths(data).length)} paths`}
>
  {#snippet controls()}
    <RadioGroup
      label="Cut by"
      options={CUTS.map((c) => ({ value: c.label, label: c.label }))}
      bind:value={label}
    />
  {/snippet}
  {#snippet children(products: Products)}<Chart {products} {cut} />{/snippet}
  {#snippet table(data: Products)}
    {@const all = count(data.cells)}
    <caption class="pb-1 text-left text-secondary">
      Each percentage is a share of its column's loans.
    </caption>
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>{DIMS[a].label} · {DIMS[b].label}</th>
        {#each LENDER_KIND_ORDER as k (k)}
          <th class={TABLE.thNum} title={LENDER_KINDS[k].gloss}>{LENDER_KINDS[k].plural}</th>
        {/each}
        <th class={TABLE.thNum}>All</th>
      </tr>
    </thead>
    <tbody>
      {#each [...paths(data), { label: "All loans", gloss: "", ...all }] as r (r.label)}
        <tr class="{TABLE.row} last:font-medium">
          <td class={TABLE.td} title={r.gloss}>{r.label}</td>
          {#each LENDER_KIND_ORDER as k (k)}
            <td class={TABLE.num}>
              {formatCount(r.byKind[k])}
              <span class={TABLE.aside}>{formatPercent(r.byKind[k] / all.byKind[k], 1)}</span>
            </td>
          {/each}
          <td class={TABLE.num}>
            {formatCount(r.loans)}
            <span class={TABLE.aside}>{formatPercent(r.loans / all.loans, 1)}</span>
          </td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Section>
