<script lang="ts">
  import { formatChange, formatCount, formatDollars, formatDollarsShort } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { COLOURS, NOTES, loadPlaces, type Places } from "./load";

  const load = loadPlaces();
</script>

<Section
  title="About half of all jobs are in a few big counties, and they pay more"
  deck={(p?: Places) =>
    `Each dot is a county in ${String(p?.year ?? "the latest year")}, on log scales. In the margins, bars show each range's share of jobs and the stepped line its share of counties.`}
  {load}
  what="a year of county totals"
  height="570px"
>
  {#snippet children(p: Places)}
    <div class="font-chart flex flex-wrap gap-x-4 gap-y-1 mark-label">
      {#each [true, false] as big (big)}
        {@const half = p.counties.filter((c) => c.big === big)}
        {@const jobs = half.reduce((sum, c) => sum + c.jobs, 0)}
        {@const pay = half.reduce((sum, c) => sum + c.pay * c.jobs, 0) / jobs}
        <span class="inline-flex items-center gap-1.5">
          <span class="on-white rounded-[2px] p-0.5">
            <span
              class="block size-2 rounded-full"
              style:background-color={big ? COLOURS.big : COLOURS.rest}
            ></span>
          </span>
          {big
            ? `The ${formatCount(half.length)} biggest counties, with half the jobs`
            : `The other ${formatCount(half.length)}`}: average pay {formatDollarsShort(pay)}
        </span>
      {/each}
      <span class="inline-flex items-center gap-1.5">
        <span class="on-white rounded-[2px] px-0.5 py-[5px]">
          <span class="block h-0.5 w-5 bg-ink"></span>
        </span>
        Trend
      </span>
    </div>
    <Chart places={p} />
  {/snippet}
  {#snippet table(p: Places)}
    <TableView
      summary="{formatCount(p.counties.length)} counties"
      columns={["County", "Rank", "Jobs", "Pay per job", "Pay vs trend"]}
      rows={p.counties.map((c) => ({
        key: c.code,
        cells: [
          `${c.name}${NOTES.has(c.code) ? ` (${NOTES.get(c.code) ?? ""})` : ""}`,
          formatCount(c.rank),
          formatCount(c.jobs),
          formatDollars(c.pay),
          formatChange(c.pay / p.trend(c.jobs) - 1, 0),
        ],
      }))}
    />
  {/snippet}
</Section>
