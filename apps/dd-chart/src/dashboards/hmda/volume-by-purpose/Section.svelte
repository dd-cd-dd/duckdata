<script lang="ts">
  import { loadYears } from "../data";
  import { formatCompact, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Pending from "../Pending.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { PURPOSES, loadOriginations, readingOrder, type Column, type Originations } from "./load";

  // The filers' yearly totals draw the frame; then each year's loans fill in, in reading order.
  let columns = $state.raw<readonly Column[]>([]);
  let reading = $state<number>();
  let failed = $state("");

  async function start() {
    let what = "which years HMDA holds";
    try {
      const years = await loadYears();
      columns = years.map((y) => ({ ...y, originations: undefined }));
      // Every year's read starts now (its bytes are fetched in parallel); they are drawn in order.
      const loads = readingOrder(years).map((year) => {
        const load = loadOriginations(year);
        load.catch(() => undefined);
        return { year, load };
      });
      for (const { year, load } of loads) {
        reading = year;
        what = `${String(year)}'s loans`;
        const originations = await load;
        columns = columns.map((c) => (c.year === year ? { ...c, originations } : c));
      }
    } catch (error: unknown) {
      failed = `Could not read ${what}: ${String(error)}`;
    } finally {
      reading = undefined;
    }
  }

  const loaded = $derived(
    columns.flatMap((c) => (c.originations ? [{ year: c.year, o: c.originations }] : [])),
  );
  const done = $derived(columns.length > 0 && loaded.length === columns.length);
  const band = (o: Originations, key: (typeof PURPOSES)[number]["key"]): number =>
    o.bands[PURPOSES.findIndex((p) => p.key === key)] ?? 0;

  function takeaway(): string {
    const by = (pick: (o: Originations) => number) =>
      loaded.toSorted((a, b) => pick(b.o) - pick(a.o));
    const refi = by((o) => band(o, "refinance"));
    const [peak, trough] = [refi[0], refi.at(-1)];
    const purchase = by((o) => band(o, "purchase"));
    const [hi, lo] = [purchase[0], purchase.at(-1)];
    if (peak === undefined || trough === undefined || hi === undefined || lo === undefined)
      return "";
    const fall = band(peak.o, "refinance") / band(trough.o, "refinance");
    return `Refinancing went from ${formatCompact(band(peak.o, "refinance"))} loans in ${String(peak.year)}${band(peak.o, "refinance") > band(peak.o, "purchase") ? ", more than were made to buy homes," : ""} to ${formatCompact(band(trough.o, "refinance"))} in ${String(trough.year)}: a ${String(Math.round(fall))}-fold fall. Home-purchase loans only moved between ${formatCompact(band(lo.o, "purchase"))} and ${formatCompact(band(hi.o, "purchase"))} a year.`;
  }
  /** Both kinds of refinancing as a share of the year's loans, at the busiest and quietest years. */
  function caption(): string {
    const refi = (o: Originations) => (band(o, "refinance") + band(o, "cashout")) / o.total;
    const ranked = loaded.toSorted((a, b) => refi(b.o) - refi(a.o));
    const [hi, lo] = [ranked[0], ranked.at(-1)];
    if (hi === undefined || lo === undefined) return "";
    return `Refinancing of both kinds was ${formatPercent(refi(hi.o))} of the loans made in ${String(hi.year)} and ${formatPercent(refi(lo.o))} in ${String(lo.year)}.`;
  }
  const unstated = $derived(loaded.reduce((s, l) => s + l.o.unstated, 0));
</script>

<Section
  title="Loans made each year: the refinance wave"
  deck="Home loans made each year in HMDA, by what they were for. The figures under the years count plain refinances alone."
  start={() => void start()}
>
  <p class="min-h-10 text-sm xl:min-h-5">{done ? takeaway() : ""}</p>
  <Key
    items={PURPOSES.toReversed().map((p) => ({ label: p.label, colour: p.fill, gloss: p.gloss }))}
    mark="square"
    label="Loan purposes, top of the stack first"
  />
  {#if loaded.length === 0}
    <Pending
      height="h-[340px] sm:h-[400px]"
      label={reading === undefined
        ? "Reading which years HMDA holds…"
        : `Reading ${String(reading)}'s originations (about 10 MB a year; the other years follow)…`}
      error={failed}
    />
  {:else}
    {#if failed !== ""}
      <p class="on-white rounded px-2 py-1 text-sm break-words text-red-700">{failed}</p>
    {/if}
    <Chart {columns} waiting={failed === ""} />
  {/if}
  {#snippet notes()}
    <p class="min-h-5 text-sm text-secondary">
      {#if reading !== undefined && loaded.length > 0}
        Reading {reading}'s loans ({loaded.length + 1} of {columns.length} years)…
      {:else if done}
        {caption()} Hover a year, or focus the chart and use the arrow keys, for its numbers.
      {/if}
    </p>
    <p class="text-xs text-secondary">
      Originated loans only: a loan bought from another lender would count twice. Where plain
      refinancing ends and cash-out begins is each lender's own rule. {unstated > 0
        ? `${formatCompact(unstated)} originations with no purpose given are in the dark grey band.`
        : ""}
    </p>
    {#if done}
      <TableView summary="{columns.length} years">
        <thead>
          <tr class={TABLE.head}>
            <th class={TABLE.th}>Year</th>
            {#each PURPOSES as purpose (purpose.key)}
              <th class={TABLE.thNum} title={purpose.gloss}>{purpose.label}</th>
            {/each}
            <th class={TABLE.thNum}>Originated</th>
            <th class={TABLE.thNum}>All records</th>
          </tr>
        </thead>
        <tbody>
          {#each columns as c (c.year)}
            {@const o = c.originations ?? { bands: [], total: 0, unstated: 0 }}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{c.year}</td>
              {#each PURPOSES as purpose, b (purpose.key)}
                {@const n = o.bands[b] ?? 0}
                <td class={TABLE.num}>
                  {formatCompact(n)} <span class={TABLE.aside}>{formatPercent(n / o.total)}</span>
                </td>
              {/each}
              <td class={TABLE.num}>{formatCompact(o.total)}</td>
              <td class={TABLE.num}>{formatCompact(c.records)}</td>
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
