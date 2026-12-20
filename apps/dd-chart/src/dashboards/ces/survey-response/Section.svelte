<script lang="ts">
  import { formatMonth, formatList } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { MEASURES, loadSurvey, yearOf, type Measure, type Survey } from "./model";

  const load = loadSurvey();

  /** The section's finding, from the data: every number is a 12-month average. */
  function takeaway(s: Survey): string {
    const n = (v: number) => `${String(Math.round(v))}%`;
    const year = (i: number) => String(yearOf(i));
    const then = s.months.find((m) => m.index === s.peak.index)?.smooth.c3;
    return `Over the past year a month's jobs number was first published with about ${n(s.recent.pct)} of the sample in hand, down from ${n(s.peak.pct)} at the ${year(s.peak.index)} peak; the two revisions that follow add ${String(Math.round(s.recentFinal - s.recent.pct))} points more${then === undefined ? "" : `, against ${String(Math.round(then - s.peak.pct))} then`}. Fewer businesses answer at all: the private response rate has fallen from ${n(s.responsePeak.pct)} (${year(s.responsePeak.index)}) to ${n(s.responseRecent.pct)}.`;
  }

  /** Each year's mean of every rate over the months that have one: the table view's rows. */
  function years(s: Survey) {
    const by = new Map<number, Record<Measure, number[]>>();
    for (const m of s.months) {
      const y = by.get(yearOf(m.index)) ?? { c1: [], c2: [], c3: [], rr: [] };
      for (const k of MEASURES) {
        const v = m.rates[k];
        if (typeof v === "number") y[k].push(v);
      }
      by.set(yearOf(m.index), y);
    }
    const cell = (vs: readonly number[]) =>
      vs.length === 0 ? "–" : (vs.reduce((a, b) => a + b, 0) / vs.length).toFixed(1);
    return [...by]
      .toSorted(([a], [b]) => b - a)
      .map(([year, v]) => ({
        year,
        cells: MEASURES.map((k) => cell(v[k])),
        months: v.c1.length,
      }));
  }
</script>

<Frame
  title="Behind each estimate: how much of the sample had reported"
  deck="Share of the survey's sample collected when each month is first published and when it is revised one and two months later, since 1981; below, the share of sampled private businesses that responded at all, since 2009."
  {load}
  what="collection_rates"
  height="430px"
  {takeaway}
>
  {#snippet children(survey: Survey)}
    <Chart {survey} />
  {/snippet}
  {#snippet notes(survey: Survey)}
    <p class="text-sm text-secondary">
      Areas are 12-month averages: the dark one is what the first print rests on, the lighter bands
      what arrives in time for the revisions a month and two months later. The thin line is each
      month's own first print, which has moved {survey.jitter.toFixed(1)} points a month on average over
      the past five years. Since the mid-2010s the dark area has shrunk and the middle band has widened:
      more of each number now comes in after it is first reported.{survey.unprinted.length > 0
        ? ` ${formatList(survey.unprinted.map(formatMonth))} ${survey.unprinted.length === 1 ? "has" : "have"} no first-print rate: the 2025 lapse in federal funding delayed that release.`
        : ""}
    </p>
    {@const rows = years(survey)}
    <p class="text-xs text-secondary">
      The table's yearly figures are means of the months that have each rate: a year still closing,
      or with a month missing, averages fewer than twelve.
    </p>
    <TableView
      summary="{rows.length} years"
      columns={[
        "Year",
        "First print, %",
        "First revision, %",
        "Second revision, %",
        "Response rate, %",
        "Months printed",
      ]}
      rows={rows.map((r) => ({
        key: String(r.year),
        cells: [String(r.year), ...r.cells, String(r.months)],
      }))}
    />
  {/snippet}
</Frame>
