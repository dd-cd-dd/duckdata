<script lang="ts">
  import { formatMonth, formatPercent } from "../format";
  import Frame from "../Frame.svelte";
  import Loaded from "../Loaded.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadRates, type Month } from "./load";
  import { formatGap, formatRuns, gap, summarise, year, type Summary } from "./model";

  const load = loadRates().then((months) => ({ months, summary: summarise(months) }));

  function takeaway(s: Summary): string {
    return [
      `Over ${String(s.count)} months since ${formatMonth(s.first.month)} the 30-year rate has tracked the Fed's (correlation ${s.r.toFixed(2)}), but only ${String(Math.round(s.slope * 100))} basis points for every point of policy, and the fitted line meets a zero policy rate at ${s.intercept.toFixed(1)}%.`,
      s.zeroLow === undefined
        ? ""
        : `In the ${String(s.zero.length)} months the Fed held its rate near zero (${formatRuns(s.zeroRuns)}), a mortgage never cost less than ${formatPercent(s.zeroLow.mortgage)} (${formatMonth(s.zeroLow.month)}).`,
      s.inverted.length === 0
        ? "A mortgage has never cost less than the Fed's rate."
        : `A mortgage cost less than the Fed's rate in only ${String(s.inverted.length)} months, all in ${formatRuns(s.invertedRuns)}, when the Fed's own rate stood at ${String(Math.floor(Math.min(...s.inverted.map((m) => m.funds))))}% or more.`,
    ]
      .filter((t) => t !== "")
      .join(" ");
  }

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
  title="The 30-year mortgage rate against the Fed's rate"
  deck="Each month's average 30-year fixed mortgage rate, from Freddie Mac's weekly survey, against the effective federal funds rate, its dots joined in date order and coloured by date; then the same two rates over time on the same scale, with the gap between them shaded. Hover or use the arrow keys for any month."
>
  <Loaded {load} what="the mortgage and federal funds rates" height="632px">
    {#snippet children({ months, summary }: { months: readonly Month[]; summary: Summary })}
      {@const rows = years(months)}
      <p class="text-sm">{takeaway(summary)}</p>
      <div class="on-black">
        <Chart {months} {summary} />
      </div>
      <p class="text-sm text-secondary">
        Points above the diagonal are months a mortgage cost more than the Fed's overnight rate; in
        the pink corner, and at the pink ticks along the time axis, it cost less.
      </p>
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
  </Loaded>
</Frame>
