<script lang="ts">
  import { LENDER_KIND_NOTE, LENDER_KIND_ORDER, LENDER_KINDS } from "../data";
  import { formatCompact, formatCount, formatPercent } from "../format";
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

  /** What each cut says in a sentence: one qualitative line, true of the latest year's data. */
  const CAPTIONS: Readonly<Record<Preset["key"], string>> = {
    "lien-structure":
      "Non-banks' loans are mostly first-lien 30-year fixed. Lines of credit and second liens come mostly from banks and credit unions, and so do nearly all the loans whose structure the lender did not have to report.",
    "structure-buyer":
      "Non-banks sell most of what they make: to Fannie Mae and Freddie Mac, to other lenders and into Ginnie Mae pools. Banks and credit unions mostly keep theirs, and nearly all of their lines of credit and adjustable-rate loans.",
    "type-buyer":
      "FHA and VA loans are nearly all non-banks', and most go into Ginnie Mae pools or to another lender. Conventional loans are the ones kept or sold to Fannie Mae and Freddie Mac.",
    "purpose-lien":
      "Home purchases are almost all first liens. Home-improvement and other-purpose loans are mostly second liens, and most of those come from banks and credit unions.",
    "structure-business":
      "A business or investment loan is more often adjustable-rate or fixed for an unusual term than a personal one, and seldom a line of credit. A loan whose structure was not reported nearly always lacks its business use too: the same lenders leave both out.",
  };

  type Keep = (c: Cell) => boolean;
  /** The loans of the cells `keep` keeps. */
  const loans = (d: Products, keep: Keep): number =>
    d.cells.reduce((s, c) => s + (keep(c) ? c.loans : 0), 0);
  /** The share of the loans `of` keeps that `who` keeps too, as a percentage. */
  const pct = (d: Products, who: Keep, of: Keep): string =>
    formatPercent(loans(d, both(who, of)) / loans(d, of));
  const is =
    <K extends keyof Cell>(key: K, value: Cell[K]): Keep =>
    (c) =>
      c[key] === value;
  const both =
    (a: Keep, b: Keep): Keep =>
    (c) =>
      a(c) && b(c);
  const all: Keep = () => true;
  const nonbank = is("kind", "nonbank");
  const deposit: Keep = (c) => !nonbank(c);
  const kept = is("buyer", "not_sold");
  const sold: Keep = (c) => !kept(c);
  const unreported = is("structure", "unknown");
  const second = is("lien", "subordinate_lien");
  const improvement = is("purpose", "home_improvement");

  /** What each cut shows, in the latest year's figures. */
  const TAKEAWAYS: Readonly<Record<Preset["key"], (d: Products) => string>> = {
    "lien-structure": (d) =>
      `Non-bank lenders made ${pct(d, nonbank, all)} of ${String(d.year)}'s ${formatCompact(d.loans)} loans, ${pct(d, nonbank, is("lien", "first_lien"))} of first liens and ${pct(d, nonbank, is("structure", "fixed_30"))} of 30-year fixed; banks and credit unions made ${pct(d, deposit, second)} of second liens and ${pct(d, deposit, is("structure", "line"))} of lines of credit.`,
    "structure-buyer": (d) =>
      `Non-bank lenders sold ${pct(d, sold, nonbank)} of their ${String(d.year)} loans within the year; banks and credit unions kept ${pct(d, kept, deposit)} of theirs, and ${pct(d, kept, both(deposit, is("structure", "line")))} of their lines of credit.`,
    "type-buyer": (d) =>
      `Non-bank lenders made ${pct(d, nonbank, is("type", "fha"))} of ${String(d.year)}'s FHA loans, ${pct(d, nonbank, is("type", "va"))} of VA loans and ${pct(d, nonbank, is("buyer", "ginnie_mae"))} of those pooled for Ginnie Mae; banks and credit unions made ${pct(d, deposit, is("type", "conventional"))} of conventional loans.`,
    "purpose-lien": (d) =>
      `In ${String(d.year)}, ${pct(d, is("lien", "first_lien"), is("purpose", "home_purchase"))} of home-purchase loans were first liens but ${pct(d, second, improvement)} of home-improvement loans were second liens, ${pct(d, deposit, both(second, improvement))} of those from banks and credit unions.`,
    "structure-business": (d) =>
      `Of the ${formatCompact(loans(d, unreported))} loans of ${String(d.year)} whose structure was not reported, ${pct(d, deposit, unreported)} came from banks and credit unions, and ${pct(d, is("business", "unknown"), unreported)} lack their business use too.`,
  };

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
  title="Who makes which loans: non-banks the 30-year fixed, banks and credit unions the second liens"
  deck="{data
    ? `${String(data.year)}'s`
    : "The latest year's"} originated loans, followed from the type of lender that made them through two cuts of the product. Every column holds the same loans; a ribbon's width is the loans that took that path, coloured by lender type; hatched blocks are loans whose lender did not have to say."
  {start}
>
  <p class="min-h-10 text-sm">{data ? TAKEAWAYS[preset.key](data) : ""}</p>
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
  {#snippet notes()}
    {#if data !== undefined}
      <p class="min-h-10 text-sm text-secondary xl:min-h-5">{CAPTIONS[preset.key]}</p>
      <ul class="list-disc space-y-0.5 pl-4 text-xs text-secondary">
        <li>
          Loans made in {data.year} only, counted, not summed: a loan bought can be another filer's origination
          counted again, and a line's amount is its credit limit, a reverse mortgage's its principal limit.
        </li>
        <li>
          Not reported, hatched: under a partial exemption smaller banks and credit unions need not
          say whether a loan is a line of credit or a reverse mortgage, nor its rate type, term or
          business use. Those loans are shown apart, not guessed.
        </li>
        <li>
          30-year and 15-year mean terms of 360 and 180 months; adjustable means an introductory
          rate period. 'Who bought it' counts sales within the calendar year only, and 'another
          lender' is often an aggregator that files the loan again as bought.
        </li>
        <li>{LENDER_KIND_NOTE}</li>
      </ul>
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
