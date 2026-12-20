<script lang="ts">
  import { formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRates, type Month } from "./load";
  import { formatGap, gap, year } from "./model";

  const load = loadRates();

  /** Annual means for the table view, from the months each year holds. */
  function years(months: readonly Month[]) {
    const by = new Map<number, Month[]>();
    for (const m of months) by.set(year(m.month), [...(by.get(year(m.month)) ?? []), m]);
    return [...by].map(([y, ms]) => {
      const mean = (f: (m: Month) => number): number =>
        ms.reduce((s, m) => s + f(m), 0) / ms.length;
      return {
        y,
        mortgage: mean((m) => m.mortgage),
        funds: mean((m) => m.funds),
        gap: mean(gap),
        inverted: ms.filter((m) => gap(m) < 0).length,
      };
    });
  }
</script>

<Frame
  title="Mortgage rates follow the Fed's, but not all the way down"
  deck="Monthly average 30-year fixed mortgage rate and federal funds rate, against each other and over time. Red is where a mortgage cost less than the Fed's rate."
  {load}
  what="the mortgage and federal funds rates"
  height="607px"
>
  {#snippet children(months: readonly [Month, ...Month[]])}
    <Chart {months} />
  {/snippet}
  {#snippet table(months: readonly [Month, ...Month[]])}
    {@const rows = years(months)}
    <TableView summary="{rows.length} years">
      <thead>
        <tr>
          {#each ["Year", "30-year mortgage", "Federal funds", "Gap", "Months inverted"] as h (h)}
            <th>{h}</th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each rows as r (r.y)}
          <tr>
            <td>{r.y}</td>
            <td>{formatPercent(r.mortgage)}</td>
            <td>{formatPercent(r.funds)}</td>
            <td>{formatGap(r.gap)}</td>
            <td>{r.inverted}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
