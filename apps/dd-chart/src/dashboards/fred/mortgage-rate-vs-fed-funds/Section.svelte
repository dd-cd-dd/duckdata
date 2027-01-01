<script lang="ts">
  import { formatPercent, formatSigned } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { loadRates, type Month } from "./load";

  const load = loadRates();

  /** Annual means for the table view, newest first, from the months each year holds. */
  function years(months: readonly Month[]) {
    const yearOf = (m: Month): number => Math.floor(m.month / 12);
    return [...new Set(months.map(yearOf))].toReversed().map((year) => {
      const held = months.filter((m) => yearOf(m) === year);
      return {
        year,
        months: held.length,
        mortgage: held.reduce((sum, m) => sum + m.mortgage, 0) / held.length,
        funds: held.reduce((sum, m) => sum + m.funds, 0) / held.length,
        red: held.filter((m) => m.mortgage < m.funds).length,
      };
    });
  }
</script>

<Frame
  title="Mortgage rates follow the Fed's, but not all the way down"
  deck="Monthly average 30-year fixed mortgage rate and federal funds rate, against each other and over time. Red is where a mortgage cost less than the Fed's rate."
  {load}
  what="the mortgage and federal funds rates"
  height="609px"
  summary={(months: readonly Month[]) => `${String(years(months).length)} years`}
>
  {#snippet children(months: readonly [Month, ...Month[]])}
    <Chart {months} />
  {/snippet}
  {#snippet table(months: readonly [Month, ...Month[]])}
    <thead>
      <tr>
        {#each ["Year", "Mortgage", "Fed funds", "Gap, points", "Months in red"] as h (h)}
          <th>{h}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each years(months) as r (r.year)}
        <tr>
          <td>{r.year}{r.months < 12 ? ` (${String(r.months)} months)` : ""}</td>
          <td>{formatPercent(r.mortgage)}</td>
          <td>{formatPercent(r.funds)}</td>
          <td>{formatSigned(r.mortgage - r.funds, 2)}</td>
          <td>{r.red}</td>
        </tr>
      {/each}
    </tbody>
  {/snippet}
</Frame>
