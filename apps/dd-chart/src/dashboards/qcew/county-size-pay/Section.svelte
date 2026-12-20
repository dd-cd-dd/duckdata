<script lang="ts">
  import { formatChange, formatCount, formatDollars } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { COLOURS, NOTES, loadPlaces, type Places } from "./load";

  const load = loadPlaces();
  let year = $state("the latest year");
  load.then(
    (p) => (year = String(p.year)),
    () => undefined,
  );
</script>

<Section
  title="Half of all jobs are in a few big counties, and they pay more"
  deck="Each dot is a county in {year}, by its number of jobs and its average pay per job, both on log scales. Along each axis the bars count jobs and the stepped line counts counties."
  {load}
  what="a year of county totals"
  height="570px"
>
  {#snippet children(p: Places)}
    <div class="font-chart flex flex-wrap gap-x-4 gap-y-1 mark-label">
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full" style:background-color={COLOURS.big}></span>
        The {formatCount(p.half)} counties with the most jobs, which hold half of all jobs
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full" style:background-color={COLOURS.rest}></span>
        The other {formatCount(p.counties.length - p.half)} counties
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="h-0.5 w-5 bg-ink"></span>
        Trend
      </span>
    </div>
    <Chart places={p} mark={marked.state} />
  {/snippet}
  {#snippet table(p: Places)}
    <TableView
      summary="{formatCount(p.counties.length)} counties"
      columns={["County", "Rank", "Jobs", "Pay per job", "vs the line"]}
      rows={p.counties.map((c) => ({
        key: c.code,
        cells: [
          `${c.name}${NOTES.has(c.code) ? ` (${NOTES.get(c.code) ?? ""})` : ""}`,
          formatCount(c.rank),
          formatCount(c.jobs),
          formatDollars(c.pay),
          formatChange(c.vsFit - 1, 0),
        ],
      }))}
    />
  {/snippet}
</Section>
