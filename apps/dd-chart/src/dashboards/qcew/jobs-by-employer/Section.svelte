<script lang="ts">
  import { formatCompact, formatMonth } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { EMPLOYERS, NAMES, loadJobs, type Jobs } from "./load";

  const load = loadJobs();

  /** One row per year, newest first: each employer's average month, and its lowest and highest. */
  const byYear = (jobs: Jobs) =>
    Array.from({ length: Math.ceil(jobs.length / 12) }, (_, y) => {
      const [jan, end] = [y * 12, Math.min(y * 12 + 12, jobs.length)];
      const year = String(jobs.first / 12 + y);
      return {
        key: year,
        cells: [
          `${year}${end - jan < 12 ? `, ${String(end - jan)} months` : ""}${end > jobs.preliminary ? ", preliminary" : ""}`,
          ...EMPLOYERS.map((e) => {
            const v = jobs.series[e].slice(jan, end);
            return `${formatCompact(v.reduce((a, b) => a + b, 0) / v.length)} (${formatCompact(Math.min(...v))}–${formatCompact(Math.max(...v))})`;
          }),
        ],
      };
    }).reverse();

  /** "To Jun 2026, preliminary from Jan 2026." */
  const span = ({ first, length, preliminary }: Jobs) =>
    `To ${formatMonth(first + length - 1)}${preliminary < length ? `, preliminary from ${formatMonth(first + preliminary)}` : ""}.`;
</script>

<Section
  title="Private jobs follow the economy, local government's the school year"
  deck={(jobs?: Jobs) =>
    `Jobs each month by kind of employer, not seasonally adjusted, with the 12-month average as a smooth line. Equal heights are equal percentage changes. Shaded: private employers had fewer jobs than a year before. ${jobs ? span(jobs) : ""}`}
  {load}
  what="national employment by quarter"
  height="684px"
>
  {#snippet children(jobs: Jobs)}
    <Chart {jobs} />
  {/snippet}
  {#snippet table(jobs: Jobs)}
    {@const rows = byYear(jobs)}
    <TableView
      summary="{rows.length} years: average month (lowest–highest)"
      columns={["Year", ...EMPLOYERS.map((e) => NAMES[e])]}
      {rows}
    />
  {/snippet}
</Section>
