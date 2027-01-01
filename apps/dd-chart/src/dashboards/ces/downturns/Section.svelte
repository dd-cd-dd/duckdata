<script lang="ts">
  import { formatChange, formatJobs, formatMonth } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadDownturns, type Downturns } from "./model";

  const load = loadDownturns();
  let active = $state("");
</script>

<Frame
  title="Until 2020, each jobs downturn since 1980 lasted longer than the last"
  deck="Nonfarm payroll jobs, seasonally adjusted. A downturn is six months or more below a peak, until jobs are back at it. Blue: the deepest; orange: the longest."
  {load}
  what="monthly payroll jobs since 1939"
  height="597px"
>
  {#snippet children({ series, episodes }: Downturns)}
    <Chart {series} {episodes} bind:active />
  {/snippet}
  {#snippet table({ episodes }: Downturns)}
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
      rows={episodes.toReversed().map((e) => ({
        key: e.key,
        cells: [
          e.label,
          formatMonth(e.peak.month),
          formatJobs(e.peak.jobs),
          formatMonth(e.trough.month),
          formatChange(e.depth),
          formatJobs(e.peak.jobs - e.trough.jobs),
          e.regained ? formatMonth(e.end.month) : "not yet",
          `${String(e.months)}${e.regained ? "" : "+"}`,
        ],
      }))}
      bind:active
    />
  {/snippet}
</Frame>
