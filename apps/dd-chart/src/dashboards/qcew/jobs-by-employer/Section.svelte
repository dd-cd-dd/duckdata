<script lang="ts">
  import { formatCompact } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { EMPLOYERS, NAMES, loadJobs, type Jobs } from "./load";

  const load = loadJobs();

  /** One row per year: each employer's average month, and its lowest and highest. */
  function byYear(jobs: Jobs) {
    const years = new Map<number, number[]>();
    for (let i = 0; i < jobs.length; i++) {
      const year = Math.floor((jobs.first + i) / 12);
      years.set(year, [...(years.get(year) ?? []), i]);
    }
    return [...years].map(([year, months]) => ({
      key: String(year),
      cells: [
        `${String(year)}${months.length < 12 ? ` (${String(months.length)} months)` : ""}`,
        ...EMPLOYERS.map((e) => {
          const v = months.map((i) => jobs.series[e].jobs[i] ?? 0);
          return `${formatCompact(v.reduce((a, b) => a + b, 0) / v.length)} (${formatCompact(Math.min(...v))}–${formatCompact(Math.max(...v))})`;
        }),
      ],
    }));
  }
</script>

<Section
  title="Private jobs follow the economy, local government's the school year"
  deck="Jobs each month by kind of employer, not seasonally adjusted, with the 12-month average as a smooth line. Equal heights are equal percentage changes. Shaded: private employers had fewer jobs than a year before."
  {load}
  what="every quarter of national employment since 1990"
  height="684px"
>
  {#snippet children(jobs: Jobs)}
    <Chart {jobs} />
  {/snippet}
  {#snippet table(jobs: Jobs)}
    <TableView
      summary="{byYear(jobs).length} years: average month (lowest–highest)"
      columns={["Year", ...EMPLOYERS.map((e) => NAMES[e])]}
      rows={byYear(jobs)}
    />
  {/snippet}
</Section>
