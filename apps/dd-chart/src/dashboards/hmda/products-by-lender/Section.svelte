<script lang="ts">
  import { LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadProducts } from "./load";
  import { DIMS, PRESETS, type Cell, type Preset, type Products, type Value } from "./model";

  let data = $state.raw<Products>();
  let failed = $state("");
  let preset = $state<Preset>(PRESETS[0]);

  function start() {
    loadProducts().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the originations: ${String(error)}`),
    );
  }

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
  const rows = $derived.by(() => {
    if (data === undefined) return [];
    const d = data;
    const [a, b] = preset.dims;
    const [firsts, seconds]: readonly [readonly Value[], readonly Value[]] = [
      DIMS[a].values,
      DIMS[b].values,
    ];
    return firsts.flatMap((va) =>
      seconds.flatMap((vb) => {
        const here: Keep = (c) => c[a] === va.key && c[b] === vb.key;
        const byKind = LENDER_KIND_ORDER.map((k) => loans(d, both(is("kind", k), here)));
        const total = loans(d, here);
        return total === 0
          ? []
          : [
              {
                key: `${va.key}:${vb.key}`,
                label: `${va.label} · ${vb.label}`,
                gloss: `${va.label}: ${va.gloss}. ${vb.label}: ${vb.gloss}.`,
                byKind,
                loans: total,
              },
            ];
      }),
    );
  });
  const totals = $derived(
    LENDER_KIND_ORDER.map((_, i) => rows.reduce((s, r) => s + (r.byKind[i] ?? 0), 0)),
  );
</script>

<Section
  title="Banks and non-bank lenders make different kinds of loan"
  deck="{data
    ? `Loans made in ${String(data.year)}`
    : 'Loans made in the latest year'}, from the type of lender through two cuts of the product. A ribbon's width is its number of loans; hatching is what the lender did not have to report."
  {start}
>
  <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
    <legend class="float-left mr-1 text-secondary">Cut by</legend>
    {#each PRESETS as option (option.key)}
      <label class="inline-flex cursor-pointer items-center gap-1.5">
        <input
          type="radio"
          class="accent-ink"
          name="products-by-lender-preset"
          value={option}
          bind:group={preset}
        />
        {option.label}
      </label>
    {/each}
  </fieldset>
  <Key
    items={LENDER_KIND_ORDER.map((k) => ({
      label: LENDER_KINDS[k].plural,
      colour: LENDER_KINDS[k].fill,
      gloss: LENDER_KINDS[k].gloss,
    }))}
    mark="square"
    label="Lender types"
  />
  {#if data === undefined}
    <Pending
      height="h-[420px] sm:h-[480px]"
      label="Reading the latest year's originated loans, what each was and who made it (about 20 MB)…"
      error={failed}
    />
  {:else}
    <Chart products={data} {preset} />
  {/if}
  {#snippet table()}
    {#if data !== undefined}
      <TableView summary="{rows.length} paths">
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
          {#each rows as r (r.key)}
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
            {#each totals as n, i (i)}
              <td class={TABLE.num}>
                {formatCount(n)}
                <span class={TABLE.aside}>{formatPercent(n / data.loans)}</span>
              </td>
            {/each}
            <td class={TABLE.num}>{formatCount(data.loans)}</td>
          </tr>
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
