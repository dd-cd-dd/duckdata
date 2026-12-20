<script lang="ts">
  import { quantile } from "../data";
  import { formatDollars, formatPercent, formatRatio } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    CAMPS,
    campOf,
    kept,
    loadInsurance,
    payPerJob,
    peaks,
    rate,
    share,
    taxablePerJob,
    type Insurance,
    type State,
    type Tax,
  } from "./load";

  const load = loadInsurance();

  /** The two camps and the per-job mechanism, then the contribution waves, from the data. */
  function findings(data: Insurance): { takeaway: string; caption: string } {
    const [first, last] = [data.nation[0], data.nation.at(-1)];
    if (first === undefined || last === undefined) return { takeaway: "", caption: "" };
    const median = (v: readonly number[]) => quantile(v, 0.5);
    const growth = (group: readonly State[], per: (t: Tax) => number) =>
      formatRatio(median(group.map((s) => per(s.last) / per(s.first))), 1);
    const latestShare = (group: readonly State[]) =>
      formatPercent(median(group.map((s) => share(s.last))), 1);
    const held = data.states.filter((s) => campOf(s) === CAMPS[0]);
    const lost = data.states.filter((s) => campOf(s) === CAMPS[2]);
    const example = lost.toSorted((a, b) => b.last.wages - a.last.wages)[0];
    const waves = peaks(data.nation).map((p) => ({
      peak: p,
      lag: p.year - Math.max(...data.fell.filter((y) => y < p.year)),
    }));
    const lags = [...new Set(waves.map((w) => w.lag))].join(" and ");
    const lowest = data.nation.every((t) => rate(t) >= rate(last));
    const takeaway = [
      `Two camps. ${String(held.length)} states kept at least nine tenths of their taxable share (a median ${latestShare(held)} in ${String(last.year)}): taxable wages per job grew ${growth(held, taxablePerJob)}, as pay did.`,
      `In ${String(lost.length)} it fell by a third or more, to a median ${latestShare(lost)}: pay grew ${growth(lost, payPerJob)} but taxable wages per job only ${growth(lost, taxablePerJob)}${example === undefined ? "" : ` (${example.name}: ${formatDollars(taxablePerJob(example.first))} to ${formatDollars(taxablePerJob(example.last))})`}, as if the wage base had stood still.`,
    ].join(" ");
    const mine = data.states.find((s) => marked.state !== "" && s.code.startsWith(marked.state));
    const caption = [
      `Contributions climb after private jobs are lost, peaking ${lags} years after the losses end (${waves.map((w) => `${formatDollars(rate(w.peak), 2)} in ${String(w.peak.year)}`).join(", ")}); after ${String(Math.max(...data.fell))} no wave came, and ${formatDollars(rate(last), 2)} in ${String(last.year)} is ${lowest ? `the lowest since ${String(first.year)}` : "below both peaks"}.`,
      mine === undefined
        ? ""
        : `In yellow: ${mine.name}, the state marked above, which kept ${formatPercent(kept(mine))} of its taxable share.`,
    ].join(" ");
    return { takeaway, caption };
  }

  function rows(data: Insurance) {
    const [first, last] = [data.nation[0], data.nation.at(-1)];
    const us = first && last ? [{ code: "US", name: "United States", first, last }] : [];
    return [...data.states, ...us].map((s) => ({
      key: s.code,
      strong: s.code === "US",
      cells: [
        s.name,
        formatPercent(share(s.first), 1),
        formatPercent(share(s.last), 1),
        formatDollars(taxablePerJob(s.first)),
        formatDollars(taxablePerJob(s.last)),
        formatDollars(rate(s.first), 2),
        formatDollars(rate(s.last), 2),
      ],
    }));
  }
</script>

<Section
  title="The tax behind the data: unemployment insurance by state"
  deck="QCEW is built from the reports employers file for their state's unemployment-insurance tax, so it records the tax too. Left, one line per state: the share of private wages under the state's taxable wage base in the first and the latest year, darker the more of it the state lost. Right: what employers paid into the funds per $100 of private wages, nationally."
  {load}
  what="private wages and UI tax by state"
  height="390px"
>
  {#snippet children(data: Insurance)}
    <p class="text-sm">{findings(data).takeaway}</p>
    <Chart {data} mark={marked.state} />
  {/snippet}
  {#snippet notes(data: Insurance)}
    {@const [first, last] = [data.nation[0]?.year ?? 0, data.nation.at(-1)?.year ?? 0]}
    <p class="text-sm text-secondary">{findings(data).caption}</p>
    <p class="text-xs text-secondary">
      Private ownership totals, {first}–{last} (the UI columns are 0 before {first}). The 50 states
      and DC; Puerto Rico and the Virgin Islands are outside the US total. Shaded: years with fewer
      private jobs than the year before.
    </p>
    <TableView
      summary="{data.states.length} states"
      columns={[
        "State",
        `Taxable share ${String(first)}`,
        String(last),
        `Taxable wages per job ${String(first)}`,
        String(last),
        `Paid per $100 of wages ${String(first)}`,
        String(last),
      ]}
      rows={rows(data)}
    />
  {/snippet}
</Section>
