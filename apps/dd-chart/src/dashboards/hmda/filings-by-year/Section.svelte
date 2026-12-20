<script lang="ts">
  import { LENDER_KIND_NOTE } from "../data";
  import { formatCompact, formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { loadActions, loadFilings } from "./load";
  import {
    columns,
    SPLITS,
    THRESHOLD,
    type ActionYear,
    type Column,
    type Filing,
    type Measure,
    type Split,
  } from "./model";

  let filings = $state.raw<readonly Filing[]>();
  let failed = $state("");
  let split = $state<Split>("kind");
  let measure = $state<Measure>("records");
  let actions = $state.raw<readonly ActionYear[]>();
  let actionsFailed = $state("");
  const SPLIT_KEYS: readonly Split[] = ["kind", "size", "action"];
  /** The action split's read is asked for once; a failed one is asked for again on the next choice of it. */
  let asked = false;

  // Lenders are not counted in the action split (one lender files every kind of record), where
  // area is records whatever the reader last chose.
  const shown = $derived<Measure>(split === "action" ? "records" : measure);
  const cols = $derived(filings === undefined ? [] : columns(filings, actions, split, shown));

  $effect(() => {
    if (split !== "action" || asked) return;
    asked = true;
    actionsFailed = "";
    loadActions().then(
      (a) => (actions = a),
      (error: unknown) => {
        asked = false;
        actionsFailed = `Could not read the actions taken: ${String(error)}`;
      },
    );
  });

  function start() {
    loadFilings().then(
      (f) => (filings = f),
      (error: unknown) => (failed = `Could not read the filers: ${String(error)}`),
    );
  }

  /** The latest year's figures for the current split, in words; the size split's also the 2020 to 2022 dip. */
  function takeaway(all: readonly Column[]): string {
    const col = all.at(-1);
    if (col === undefined) return "";
    const year = String(col.year);
    const block = (c: Column | undefined, key: string) =>
      c?.blocks.find((b) => b.group.key === key);
    if (split === "action") {
      const [made, bought] = [block(col, "originated"), block(col, "purchased")];
      if (made === undefined || bought === undefined) return "";
      return `A record is not a loan: ${formatPercent(made.share)} of ${year}'s were loans made; the rest are applications denied, withdrawn or not taken up (${formatPercent(1 - made.share - bought.share)}) and loans bought from other lenders (${formatPercent(bought.share)}), which can be another filer's loan counted again.`;
    }
    const lenders = col.lenders ?? 0;
    if (split === "kind") {
      const [nonbank, bank] = [block(col, "nonbank"), block(col, "bank")];
      if (nonbank?.lenders === undefined || bank?.lenders === undefined) return "";
      return `In ${year}, ${formatCount(nonbank.lenders)} non-bank lenders, ${formatPercent(nonbank.lenders / lenders)} of the ${formatCount(lenders)} that filed, filed ${formatPercent(nonbank.records / col.records)} of the ${formatCompact(col.records)} records; the ${formatCount(bank.lenders)} banks, ${formatPercent(bank.lenders / lenders)} of the filers, filed ${formatPercent(bank.records / col.records)}.`;
    }
    const [big, small] = [block(col, "50000_up"), block(col, "under_100")];
    if (big?.lenders === undefined || small?.lenders === undefined) return "";
    const smallIn = (y: number) =>
      block(
        all.find((c) => c.year === y),
        "under_100",
      )?.lenders;
    const [before, after] = [smallIn(THRESHOLD.from - 1), smallIn(THRESHOLD.to + 1)];
    const dip = all
      .filter((c) => c.year >= THRESHOLD.from && c.year <= THRESHOLD.to)
      .map((c) => ({ year: c.year, lenders: smallIn(c.year) ?? Infinity }))
      .toSorted((a, b) => a.lenders - b.lenders)[0];
    const rule =
      before === undefined || after === undefined || dip === undefined || dip.lenders === Infinity
        ? ""
        : ` Lenders filing under 100 records fell from ${formatCount(before)} in ${String(THRESHOLD.from - 1)} to ${formatCount(dip.lenders)} in ${String(dip.year)} and were back to ${formatCount(after)} in ${String(THRESHOLD.to + 1)}: for ${String(THRESHOLD.from)} to ${String(THRESHOLD.to)} data, lenders making fewer than 100 closed-end loans need not report.`;
    return `${formatCount(big.lenders)} lenders that filed 50,000 records or more filed ${formatPercent(big.records / col.records)} of ${year}'s records; the ${formatCount(small.lenders)} that filed fewer than 100 filed ${formatPercent(small.records / col.records, 1)}.${rule}`;
  }

  const CAPTIONS: Readonly<Record<Split, string>> = {
    kind: "Banks are the most numerous filers and credit unions the next, yet each files little: the non-banks, the fewest, file the most records. Their share rose from under half to three in five in the refinance wave, fell back to about half after it, and is near three in five again.",
    size: "In every year a few dozen lenders at the top file about half of the records, while thousands of small ones file slivers. The smallest band moves with the reporting rules: the dip over 2020 to 2022 is a threshold, not lenders leaving.",
    action:
      "In every year loans made are about half of the records, or a little more in the refinance wave. The rest is demand that did not become a loan, and loans bought, which can be counted twice: once by the lender that made them and again by the one that bought them.",
  };
</script>

<Section
  title="Where the records come from: banks are half the lenders, non-banks file most of the records"
  deck="Each year's filing as a column as wide as the records filed for it, cut by who filed them or by what they are: area is records throughout. Switch to lenders and area counts the lenders instead."
  {start}
>
  <p class="min-h-10 text-sm">{takeaway(cols)}</p>
  <div class="flex flex-wrap items-center gap-x-6 gap-y-1.5">
    <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <legend class="float-left mr-1 text-secondary">Split by</legend>
      {#each SPLIT_KEYS as key (key)}
        <label class="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="radio"
            class="accent-ink"
            name="filings-by-year-split"
            value={key}
            bind:group={split}
          />
          {SPLITS[key].label}
        </label>
      {/each}
    </fieldset>
    <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <legend class="float-left mr-1 text-secondary">Area is</legend>
      {#each [{ value: "records", label: "Records" }, { value: "lenders", label: "Lenders" }] as const as option (option.value)}
        {@const off = option.value === "lenders" && split === "action"}
        <label
          class="inline-flex items-center gap-1.5 {off
            ? 'cursor-not-allowed text-secondary'
            : 'cursor-pointer'}"
          title={off
            ? "A lender files every kind of record, so there is no count of lenders by what the records are"
            : undefined}
        >
          <input
            type="radio"
            class="accent-ink"
            name="filings-by-year-measure"
            value={option.value}
            checked={shown === option.value}
            disabled={off}
            onchange={() => (measure = option.value)}
          />
          {option.label}
        </label>
      {/each}
    </fieldset>
  </div>
  <Key
    items={SPLITS[split].groups.map((g) => ({ label: g.label, colour: g.fill, gloss: g.gloss }))}
    mark="square"
    label="Groups"
  />
  {#if cols.length === 0}
    <Pending
      height="h-[380px] sm:h-[440px]"
      label={filings === undefined
        ? "Reading the filers (about 0.3 MB)…"
        : "Reading the year and action taken of every record (about 8 MB, a few seconds)…"}
      error={filings === undefined ? failed : actionsFailed}
    />
  {:else}
    <Chart columns={cols} {split} measure={shown} />
  {/if}
  {#snippet notes()}
    <p class="min-h-10 text-sm text-secondary xl:min-h-5">{CAPTIONS[split]}</p>
    <ul class="list-disc space-y-0.5 pl-4 text-xs text-secondary">
      <li>
        Who does not file: lenders below the volume thresholds (25 closed-end loans in each of the
        two years before, 100 for {THRESHOLD.from} to {THRESHOLD.to} data; 200 lines of credit, 500 before
        2022), banks and credit unions under the asset floor, and lenders with no office in a metropolitan
        area. The CFPB puts coverage at 93-97% of first-lien closed-end loans and about 80% of home-equity
        lines; rural lending is the thinnest.
      </li>
      <li>
        What is not reported: bridge and construction-only loans, and land, agricultural and most
        business loans.
      </li>
      <li>
        What the public file removes: dates, the loan identifier, the address, credit scores and the
        underwriting result. Amounts and values are rounded to the middle of a $10,000 band, and age
        and debt-to-income are given in bands.
      </li>
      <li>
        What may be left out: smaller banks and credit unions may omit up to 26 data points under a
        partial exemption; who makes which loans, below, shows where.
      </li>
      <li>
        When: a year's records are due on 1 March of the next. The lake holds the CFPB's snapshot,
        frozen two to three months after that (five for 2018), so later resubmissions and late
        filers are not in it.
      </li>
      <li>
        {LENDER_KIND_NOTE} Lender size is the records a lender filed, not the closed-end loans the thresholds
        count. Split by what they are, records are the rows of the loans table, a few hundred off the
        filers' own count in 2018.
      </li>
    </ul>
    {#if filings !== undefined}
      <TableView summary="{filings.length} years by {SPLITS[split].label.toLowerCase()}">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Year</th>
            {#each SPLITS[split].groups as group (group.key)}
              <th class={TABLE.thNum} title={group.gloss}>{group.label}</th>
            {/each}
            <th class={TABLE.thNum}>Total</th>
          </tr>
        </thead>
        <tbody>
          {#each cols as col (col.year)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{col.year}</td>
              {#each col.blocks as block (block.key)}
                <td class={TABLE.num}>
                  {formatCount(block.value)}
                  <span class={TABLE.aside}>
                    {block.lenders
                      ? `${formatPercent(block.share)} · ${formatCompact(block.records / block.lenders)} records each`
                      : formatPercent(block.share)}
                  </span>
                </td>
              {/each}
              <td class={TABLE.num}>
                {formatCount(col.total)}
                {#if col.lenders}
                  <span class={TABLE.aside}
                    >· {formatCompact(col.records / col.lenders)} records each</span
                  >
                {/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
