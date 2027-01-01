<script lang="ts">
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadSurvey, type Month } from "./model";

  const load = loadSurvey();

  /** Each year's mean of every rate over the months that have one, newest first. */
  const years = (months: readonly Month[]) =>
    [...new Set(months.map((m) => Math.floor(m.month / 12)))].toReversed().map((year) => {
      const ms = months.filter((m) => Math.floor(m.month / 12) === year);
      return {
        key: String(year),
        cells: [
          `${String(year)}${ms.at(-1)?.c3 === null ? " to date" : ""}`,
          ...(["c1", "c2", "c3", "rr"] as const).map((k) => {
            const rates = ms.flatMap((m) => m[k] ?? []);
            return rates.length === 0
              ? "–"
              : (rates.reduce((a, b) => a + b, 0) / rates.length).toFixed(1);
          }),
        ],
      };
    });
</script>

<Frame
  title="The share of the sample behind the first jobs number peaked in 2015"
  deck="Share of the survey's sample in by the first print and by each revision, 12-month averages; the thin line is the monthly first print. Below, private employers' monthly response rate, which counts refusals as part of the sample."
  {load}
  what="the survey's collection rates"
  height="520px"
>
  {#snippet children(months: readonly Month[])}
    <Chart {months} />
  {/snippet}
  {#snippet table(months: readonly Month[])}
    <TableView
      summary="by year"
      columns={[
        "Year",
        "First print, %",
        "First revision, %",
        "Second revision, %",
        "Private response rate, %",
      ]}
      rows={years(months)}
    />
  {/snippet}
</Frame>
