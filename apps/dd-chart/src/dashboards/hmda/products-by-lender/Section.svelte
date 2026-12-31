<script lang="ts">
  import { LENDER_KEY, LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import Section from "../Section.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadProducts } from "./load";
  import { DIMS, PRESETS, type Cell, type Preset, type Products } from "./model";

  let key = $state<Preset["key"]>(PRESETS[0].key);
  const preset = $derived(PRESETS.find((p) => p.key === key) ?? PRESETS[0]);

  type Keep = (c: Cell) => boolean;
  /** The loans of the cells `keep` keeps. */
  const loans = (d: Products, keep: Keep): number =>
    d.cells.reduce((s, c) => s + (keep(c) ? c.loans : 0), 0);
  const is =
    <K extends keyof Cell>(key: K, value: Cell[K]): Keep =>
    (c) =>
      c[key] === value;
  const both =
    (a: Keep, b: Keep): Keep =>
    (c) =>
      a(c) && b(c);

  /** Every combination of the cut's two dimensions with loans, in DIMS order, by lender type. */
  function paths(d: Products, [a, b]: Preset["dims"]) {
    return DIMS[a].values.flatMap((va) =>
      DIMS[b].values.flatMap((vb) => {
        const here: Keep = (c) => c[a] === va.key && c[b] === vb.key;
        const total = loans(d, here);
        return total === 0
          ? []
          : [
              {
                key: `${va.key}:${vb.key}`,
                label: `${va.label} · ${vb.label}`,
                gloss: `${va.label}: ${va.gloss}. ${vb.label}: ${vb.gloss}.`,
                byKind: LENDER_KIND_ORDER.map((k) => loans(d, both(is("kind", k), here))),
                loans: total,
              },
            ];
      }),
    );
  }
</script>

<Section
  title="Banks and non-bank lenders make different kinds of loan"
  deck={(data?: Products) =>
    `Loans made in ${data ? String(data.year) : "the latest year"}, from the type of lender through two cuts of the product. A ribbon's width is its number of loans; hatching is what the lender did not have to report.`}
  what="the latest year's loans and who made them"
  load={loadProducts}
  height="h-[420px] sm:h-[480px]"
  summary={(data: Products) => `${String(paths(data, preset.dims).length)} paths`}
>
  {#snippet controls()}
    <RadioGroup
      label="Cut by"
      options={PRESETS.map((p) => ({ value: p.key, label: p.label }))}
      bind:value={key}
    />
    <Key items={LENDER_KEY} mark="square" label="Lender types" />
  {/snippet}
  {#snippet children(products: Products)}<Chart {products} {preset} />{/snippet}
  {#snippet table(data: Products)}
    <thead>
      <tr class={TABLE.head}>
        <th class={TABLE.th}>{DIMS[preset.dims[0]].label} · {DIMS[preset.dims[1]].label}</th>
        {#each LENDER_KIND_ORDER as k (k)}
          <th class={TABLE.thNum} title={LENDER_KINDS[k].gloss}>{LENDER_KINDS[k].plural}</th>
        {/each}
        <th class={TABLE.thNum}>All</th>
      </tr>
    </thead>
    <tbody>
      {#each paths(data, preset.dims) as r (r.key)}
        <tr class={TABLE.row}>
          <td class={TABLE.td} title={r.gloss}>{r.label}</td>
          {#each r.byKind as n, i (i)}
            <td class={TABLE.num}>
              {formatCount(n)}
              <span class={TABLE.aside}>{formatPercent(n / r.loans)}</span>
            </td>
          {/each}
          <td class={TABLE.num}>
            {formatCount(r.loans)}
            <span class={TABLE.aside}>{formatPercent(r.loans / data.loans, 1)}</span>
          </td>
        </tr>
      {/each}
      <tr class="border-t border-axis font-medium">
        <td class={TABLE.td}>All loans</td>
        {#each LENDER_KIND_ORDER as k (k)}{@const n = loans(data, is("kind", k))}
          <td class={TABLE.num}>
            {formatCount(n)}
            <span class={TABLE.aside}>{formatPercent(n / data.loans)}</span>
          </td>
        {/each}
        <td class={TABLE.num}>{formatCount(data.loans)}</td>
      </tr>
    </tbody>
  {/snippet}
</Section>
