<script lang="ts">
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { MEASURES, loadSurvey, yearOf, type Measure, type Survey } from "./model";

  const load = loadSurvey();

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
  title="The first jobs number rests on less of the sample than in 2015"
  deck="Share of the survey's sample collected by the first print and by each revision, 12-month averages. The thin line is each month's first print."
  {load}
  what="the survey's collection rates"
  height="430px"
>
  {#snippet children(survey: Survey)}
    <Chart {survey} />
  {/snippet}
  {#snippet table(survey: Survey)}
    {@const rows = years(survey)}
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
