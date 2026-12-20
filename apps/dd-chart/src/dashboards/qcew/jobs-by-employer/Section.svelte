<script lang="ts">
  import { formatCompact, formatMonth, formatPercent } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { EMPLOYERS, NAMES, loadJobs, type Employer, type Jobs } from "./load";

  const load = loadJobs();

  /** The fall (or rise) in an employer's jobs from month a to month b, unsigned: "16%". */
  const change = (jobs: Jobs, e: Employer, a: number, b: number) =>
    formatPercent(Math.abs((jobs.series[e].jobs[b] ?? 0) / (jobs.series[e].jobs[a] ?? 1) - 1));

  function takeaway(jobs: Jobs): string {
    const month = (i: number) => formatMonth(jobs.first + i);
    const end = jobs.length - 1;
    const [mild, deep] = [
      jobs.summers.reduce((a, b) => (b.change > a.change ? b : a)),
      jobs.summers.reduce((a, b) => (b.change < a.change ? b : a)),
    ];
    return `Private payrolls carry the business cycle; from ${month(jobs.cliff.from)} to ${month(jobs.cliff.to)} they lost ${change(jobs, "private", jobs.cliff.from, jobs.cliff.to)} of their jobs. Local government, mostly schools, sheds ${change(jobs, "local", mild.may, mild.jul)} to ${change(jobs, "local", deep.may, deep.jul)} of its jobs from May to July every year and takes them back by autumn. Federal jobs jump each census spring; down ${change(jobs, "federal", jobs.recent, end)} since ${month(jobs.recent)}, they are ${change(jobs, "federal", 0, end)} below ${month(0)}. State government grew ${change(jobs, "state", 0, end)} with barely a season.`;
  }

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
  title="Four employers, four rhythms: jobs month by month since 1990"
  deck="Jobs covered by unemployment insurance each month, not seasonally adjusted, by kind of employer: blue is every month, dark grey its 12-month average. Each panel has its own level but all share one proportional scale, so the same height (the 10% bar) is the same percentage change in every panel."
  {load}
  what="every quarter of national employment since 1990"
  height="668px"
>
  {#snippet children(jobs: Jobs)}
    <p class="text-sm">{takeaway(jobs)}</p>
    <Chart {jobs} />
  {/snippet}
  {#snippet notes(jobs: Jobs)}
    <p class="text-sm text-secondary">
      Shaded: the stretches when private employers had fewer jobs than a year before. The next chart
      takes each of them apart by private sector, and the one after it the wiggle within every year.
    </p>
    <p class="text-xs text-secondary">
      Filled jobs in the pay period including the 12th, full- and part-time alike. Months from {formatMonth(
        jobs.first + jobs.preliminary,
      )} are preliminary.
    </p>
    <TableView
      summary="{byYear(jobs).length} years: average month (lowest–highest)"
      columns={["Year", ...EMPLOYERS.map((e) => NAMES[e])]}
      rows={byYear(jobs)}
    />
  {/snippet}
</Section>
