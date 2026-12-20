<script lang="ts">
  import { formatChange, formatJobs, formatMonth } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import {
    MIN_MONTHS_BELOW,
    formatMonths,
    loadDownturns,
    span,
    type Downturns,
    type Episode,
  } from "./model";

  const load = loadDownturns();
  let active = $state("");
  let found = $state<number>();
  load.then(
    ({ episodes }) => (found = episodes.length),
    () => (found = undefined),
  );

  const COUNTS = [
    ...["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"],
    ...["eleven", "twelve", "thirteen", "fourteen", "fifteen"],
  ];
  const count = (n: number): string => COUNTS[n] ?? String(n);

  /** The run of ever slower recoveries that ends at the slowest, then the deepest fall. */
  function takeaway({ series, episodes }: Downturns): string {
    const [start, end] = [series[0], series.at(-1)];
    const done = episodes.filter((e) => e.regained);
    const deepest = episodes.reduce<Episode | undefined>(
      (low, e) => (low === undefined || e.depth < low.depth ? e : low),
      undefined,
    );
    const slowest = done.reduce<Episode | undefined>(
      (most, e) => (most === undefined || span(e) > span(most) ? e : most),
      undefined,
    );
    if (start === undefined || end === undefined || deepest === undefined || slowest === undefined)
      return "";
    const at = done.indexOf(slowest);
    let from = at;
    while (from > 0 && span(done[from - 1] ?? slowest) < span(done[from] ?? slowest)) from--;
    const run = done.slice(from, at + 1);
    return [
      `Payroll jobs grew from ${formatJobs(start.jobs)} in ${formatMonth(start.month)} to ${formatJobs(end.jobs)} in ${formatMonth(end.month)}, through ${count(episodes.length)} downturns.`,
      run.length >= 3
        ? `Each recovery from ${run[0]?.label ?? ""} to ${slowest.label} took longer than the last: ${run.map((e) => String(span(e))).join(", ")} months to win back the peak.`
        : `The slowest recovery, ${slowest.label}, took ${formatMonths(span(slowest))} to win back the peak.`,
      `${deepest.label} fell furthest, ${formatChange(deepest.depth)}, ${deepest.regained ? `yet regained its peak in ${formatMonths(span(deepest))}` : "and has not yet regained its peak"}.`,
    ].join(" ");
  }
</script>

<Frame
  title="{found === undefined
    ? 'Downturns'
    : `${count(found).charAt(0).toUpperCase()}${count(found).slice(1)} downturns`}: how far jobs fell and how long they took to come back"
  deck="Total nonfarm payroll jobs, seasonally adjusted, with each downturn shaded. Below, every downturn starts from its own peak: how deep its track goes is how far jobs fell, and how far right it runs is how long they took to get back."
  {load}
  what="monthly payroll jobs since 1939"
  height="567px"
  {takeaway}
>
  {#snippet children({ series, episodes }: Downturns)}
    <Chart {series} {episodes} bind:active />
  {/snippet}
  {#snippet notes({ episodes }: Downturns)}
    <p class="text-sm text-secondary">
      A downturn here is any stretch of at least {MIN_MONTHS_BELOW} months below the last peak. Hover
      a track or a band to pick one out.
    </p>
    <TableView
      summary="{episodes.length} downturns"
      columns={[
        "Downturn",
        "Peak",
        "Jobs at peak",
        "Trough",
        "Fall",
        "Jobs lost",
        "Peak regained",
        "Months to regain",
      ]}
      rows={episodes.map((e) => ({
        key: e.key,
        cells: [
          e.label,
          formatMonth(e.peak.month),
          formatJobs(e.peak.jobs),
          formatMonth(e.trough.month),
          formatChange(e.depth),
          formatJobs(e.peak.jobs - e.trough.jobs),
          e.regained ? formatMonth(e.end.month) : "not yet",
          `${String(span(e))}${e.regained ? "" : "+"}`,
        ],
      }))}
      {active}
      onhover={(key: string | undefined) => (active = key ?? "")}
    />
  {/snippet}
</Frame>
