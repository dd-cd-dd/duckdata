<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { loadYears } from "../data";
  import { formatCount, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { TABLE } from "../ui";
  import Chart from "./Chart.svelte";
  import { formatPoints, formatRate, loadSpread, type Spread } from "./load";

  // One query per year, all read at once, each year drawn newest first.
  let years = $state.raw<readonly number[]>([]);
  let spreads = $state.raw<ReadonlyMap<number, Spread>>(new Map());
  let reading = $state<number>();
  let failed = $state("");

  async function start() {
    try {
      years = (await loadYears()).map((y) => y.year);
      // Every year's read starts now (its bytes are fetched in parallel); they are drawn in order.
      const loads = years.toReversed().map((year) => {
        const load = loadSpread(year);
        load.catch(() => undefined);
        return { year, load };
      });
      for (const { year, load } of loads) {
        reading = year;
        spreads = new Map([...spreads, [year, await load]]);
      }
    } catch (error: unknown) {
      failed = `Could not read the ${reading === undefined ? "years" : `${String(reading)} rates`}: ${String(error)}`;
    } finally {
      reading = undefined;
    }
  }

  const all = $derived(years.flatMap((y) => spreads.get(y) ?? []));

  function takeaway(): string {
    const [first, last] = [all[0], all.at(-1)];
    if (first === undefined || last === undefined || all.length < years.length) return "";
    const low = all.reduce((a, b) => (b.median < a.median ? b : a));
    const iqr = (s: Spread) => s.q3 - s.q1;
    const tight = all.reduce((a, b) => (iqr(b) < iqr(a) ? b : a));
    const wide = all.reduce((a, b) => (iqr(b) > iqr(a) ? b : a));
    return [
      `The median 30-year rate went from ${formatRate(first.median)} in ${String(first.year)} to ${formatRate(low.median)} in ${String(low.year)} and ${formatRate(last.median)} in ${String(last.year)}.`,
      `The middle half of the year's loans spanned ${formatPoints(iqr(tight))} in ${String(tight.year)} and ${formatPoints(iqr(wide))} in ${String(wide.year)}, as rates rose within the year.`,
      `${formatPercent(last.shares.eighth)} of ${String(last.year)}'s rates are exactly on an eighth of a point (${formatPercent(first.shares.eighth)} in ${String(first.year)}), and ${formatPercent(last.shares.under)} sit just under a half or whole point, like 5.99% (${formatPercent(first.shares.under)}).`,
    ].join(" ");
  }
</script>

<Section
  title="Interest rates: the slide to 3% and the climb back"
  deck="Each row is a year of 30-year mortgages; each spike is one exact interest rate, as tall as its share of that year's loans. The bar under each row spans the middle half of the year's rates, the dot is the median."
  start={() => void start()}
>
  {#if failed !== ""}
    <p class="on-white min-h-10 rounded px-2 py-1 text-sm break-words text-red-700">{failed}</p>
  {:else if reading !== undefined}
    <p class="min-h-10 text-sm text-secondary">
      Reading the 30-year rates, newest year first: {reading} ({all.length + 1} of {years.length}),
      each about 20 MB of one table.
    </p>
  {:else}
    <p class="min-h-10 text-sm">{takeaway()}</p>
  {/if}
  <Key
    items={[
      { label: "On an eighth of a point (6.625%)", colour: palette.categorical[0] },
      { label: "Just under a half or whole point (6.49%, 5.99%)", colour: palette.categorical[1] },
      { label: "Anything else", colour: ink.axis },
    ]}
    mark="square"
    label="Spike colours"
  />
  <Chart {years} {spreads} {reading} />
  {#snippet notes()}
    <p class="text-sm text-secondary">
      Watch the hump slide to 3% by 2021, flatten across three points in 2022, then re-form near
      6.5%. The comb is the eighths of a point lenders price in; the yellow teeth beside the whole
      points are 4.99%, 5.99%, 6.99%. Hover a spike, or focus the chart and use the arrow keys, to
      read it.
    </p>
    <p class="text-xs text-secondary">
      30-year loans are those with a 360-month term and a reported rate spread, which leaves out
      purchased loans (so no loan is counted twice) and reverse mortgages but keeps home-equity
      lines and second liens with a 30-year term: about one record in eight in 2024, and four in
      five of those above 8%. Rates outside 0.5% to 20% are filing errors and dropped; the axis
      stops at 1.5% and 11%, which keeps 98.4% or more of each year.
    </p>
    {#if all.length > 0}
      <TableView summary="{all.length} years">
        <thead>
          <tr class={TABLE.head}>
            {#each ["Year", "30-year loans", "25th", "Median", "75th", "Most common", "On an eighth", "Just under", "Off the axis"] as label, i (label)}
              <th class={i === 0 ? TABLE.th : TABLE.thNum}>{label}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each all as s (s.year)}
            <tr class={TABLE.row}>
              <td class={TABLE.td}>{s.year}</td>
              {#each [formatCount(s.loans), formatRate(s.q1), formatRate(s.median), formatRate(s.q3), `${formatRate(s.mode.milli)} (${formatPercent(s.mode.loans / s.loans, 1)})`, formatPercent(s.shares.eighth, 1), formatPercent(s.shares.under, 1), formatPercent(s.outside, 1)] as value, i (i)}
                <td class={TABLE.num}>{value}</td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </TableView>
    {/if}
  {/snippet}
</Section>
