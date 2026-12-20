<script lang="ts">
  import { formatCompact, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import {
    AGE_LABEL,
    EQUITY,
    PRODUCTS,
    loadAgeProduct,
    type AgeProduct,
    type Band,
    type ProductKey,
  } from "./load";

  let data = $state.raw<AgeProduct>();
  let failed = $state("");

  /** The share of a band's loans that are one of `keys`. */
  const share = (band: Band, keys: readonly ProductKey[]): number =>
    PRODUCTS.reduce((sum, p, i) => sum + (keys.includes(p.key) ? (band.counts[i] ?? 0) : 0), 0) /
    band.total;

  function takeaway(d: AgeProduct): string {
    const [young, old] = [d.bands[0], d.bands.at(-1)];
    if (young === undefined || old === undefined) return "";
    const cross = d.bands.find((b) => share(b, EQUITY) > share(b, ["purchase"]));
    return `${formatPercent(share(young, ["purchase"]))} of loans to borrowers under 25 are to buy a home. Over 74, ${formatPercent(share(old, ["purchase"]))} are, and ${formatPercent(share(old, EQUITY))} borrow against a home already owned.${cross === undefined ? "" : ` From ${AGE_LABEL[cross.age]} on, borrowing against a home outnumbers borrowing to buy one.`}`;
  }

  /** What stays put: plain refinancing's range over the bands. */
  function caption(d: AgeProduct): string {
    const refi = d.bands.map((b) => share(b, ["refinance"]));
    return `Plain refinancing stays between ${formatPercent(Math.min(...refi))} and ${formatPercent(Math.max(...refi))} at every age: what changes is buying giving way to borrowing against the home.`;
  }
</script>

<Section
  title="What people borrow for, by age: from buying a home to borrowing against it"
  deck="Each column is one age band of the first applicant: its {data
    ? `${String(data.year)} `
    : ''}originations by what the loan is for, with the loan count beneath. The figure at the foot is the share to buy a home; the one on top, the share borrowed against a home already owned (cash-out, home-equity line or reverse mortgage)."
  start={() => {
    loadAgeProduct().then(
      (d) => (data = d),
      (error: unknown) => (failed = `Could not read the loans and applicants: ${String(error)}`),
    );
  }}
>
  <p class="min-h-10 text-sm xl:min-h-5">{data ? takeaway(data) : ""}</p>
  <Key
    items={PRODUCTS.toReversed().map((p) => ({ label: p.label, colour: p.fill, gloss: p.gloss }))}
    mark="square"
    label="Products, top of the column first"
  />
  {#if data === undefined}
    <Pending
      height="h-[340px] sm:h-[400px]"
      label="Reading the latest year's originated loans and their applicants' ages (a join of two loan-level tables, about 120 MB)…"
      error={failed}
    />
  {:else}
    <Chart {data} />
  {/if}
  {#snippet notes()}
    {#if data !== undefined}
      <p class="text-sm text-secondary">
        {caption(data)} Hover a column, or focus the chart and use the arrow keys, for its numbers.
      </p>
      <p class="text-xs text-secondary">
        Originated loans only; the age is the first applicant's, and a co-applicant may be older or
        younger. Left out: {formatCompact(data.noAge)} originations with no applicant age (businesses,
        trusts, loans bought in) and {formatCompact(data.unknownProduct)} from small lenders exempt from
        saying whether a loan is a line of credit or a reverse mortgage.
      </p>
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
