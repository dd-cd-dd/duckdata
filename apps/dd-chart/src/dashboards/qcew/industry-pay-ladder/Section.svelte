<script lang="ts">
  import { formatCount, formatDollars } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FAMILIES, loadLadder, type Ladder } from "./load";

  const load = loadLadder();
  let year = $state("the latest year");
  load.then(
    (l) => (year = String(l.year)),
    () => undefined,
  );
</script>

<Section
  title="Few jobs are in the best-paid industries"
  deck="Private industries in {year} by average pay per job, full- and part-time alike, on a log scale. A circle's area is its number of jobs; the bars add up the jobs at each step of pay."
  {load}
  what="jobs and pay for every private industry"
  height="521px"
>
  {#snippet children(ladder: Ladder)}
    <ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
      {#each FAMILIES as f (f.id)}
        <li class="inline-flex items-center gap-1.5">
          <span class="inline-block size-2.5 rounded-sm" style:background-color={f.color}></span>
          {f.label}
        </li>
      {/each}
    </ul>
    <Chart {ladder} />
  {/snippet}
  {#snippet table(ladder: Ladder)}
    <TableView
      summary="{ladder.industries.length} industries"
      columns={["Industry", "Group", "Jobs", "Pay per job", "Establishments"]}
      text={2}
      rows={ladder.industries.toReversed().map((i) => ({
        key: i.code,
        cells: [
          `${i.code} ${i.name}`,
          i.family.label,
          formatCount(i.jobs),
          formatDollars(i.pay),
          formatCount(i.establishments),
        ],
      }))}
    />
  {/snippet}
</Section>
