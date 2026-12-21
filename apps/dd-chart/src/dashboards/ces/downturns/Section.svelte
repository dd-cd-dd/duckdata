<script lang="ts">
  import { formatChange, formatJobs, formatMonth } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { loadDownturns, span, type Downturns } from "./model";

  const load = loadDownturns();
  let active = $state("");
</script>

<Frame
  title="Each jobs recovery since 1980 took longer than the last, until 2020"
  deck="Nonfarm payroll jobs, seasonally adjusted, with every fall of six months or more shaded; below, each fall from its peak until jobs recovered."
  {load}
  what="monthly payroll jobs since 1939"
  height="567px"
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
