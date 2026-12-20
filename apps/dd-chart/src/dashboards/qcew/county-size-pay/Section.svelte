<script lang="ts">
  import { STATES } from "../data";
  import { formatChange, formatCount, formatDollars, formatPercent } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { COLOURS, NOTES, loadPlaces, type Places } from "./load";

  const load = loadPlaces();
  let half = $state("…");
  load.then(
    (p) => (half = formatCount(p.half)),
    () => undefined,
  );
  const mine = $derived(STATES.get(marked.state));
</script>

<Section
  title="Half the jobs are in {half} counties, and big places pay more"
  deck="Each dot is a county: further right has more jobs, higher pays more per job, both on log scales. The black line is the fitted trend. Along each axis the bars count jobs and the outline counts counties."
  {load}
  what="a year of county totals"
  height="572px"
>
  {#snippet children(p: Places)}
    <p class="text-sm">
      In {p.year} the median county had {formatCount(p.median.jobs)} jobs paying {formatDollars(
        p.median.pay,
      )} each, but the median job was in a county of {formatCount(p.jobMedian.jobs)} paying {formatDollars(
        p.jobMedian.pay,
      )}. Only {formatCount(p.above.count)} counties pay more than the US average of {formatDollars(
        p.us.pay,
      )}, and they hold {formatPercent(p.above.share)} of the jobs.
    </p>
    <div class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs">
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full border border-ink" style:background-color={COLOURS.big}
        ></span>
        The {formatCount(p.half)} counties with the most jobs, which hold half of all jobs
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="size-2 rounded-full border border-ink" style:background-color={COLOURS.rest}
        ></span>
        The other {formatCount(p.counties.length - p.half)} counties, which hold the other half
      </span>
    </div>
    <Chart places={p} mark={marked.state} />
  {/snippet}
  {#snippet notes(p: Places)}
    <p class="text-sm text-secondary">
      Along the line each doubling of a county's jobs comes with {formatChange(
        2 ** p.fit.slope - 1,
      )} pay (r = {p.fit.r.toFixed(2)}); the small places far above it are oil fields, mines and
      national laboratories.{mine === undefined
        ? ""
        : ` Ringed: the ${formatCount(p.counties.filter((c) => c.code.startsWith(mine.fips)).length)} counties of ${mine.name}, the state marked above.`}
    </p>
    <p class="text-xs text-secondary">
      County totals of annual averages for {p.year}, all employers, {formatCount(p.counties.length)} counties
      and county equivalents in the 50 states and DC. Pay is total wages over jobs, and a part-time job
      counts as one. {formatCount(p.us.jobs - p.placed)} jobs ({formatPercent(
        1 - p.placed / p.us.jobs,
        1,
      )}) that the states could not place in a county are left out; they are counted in the US
      average.
    </p>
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
