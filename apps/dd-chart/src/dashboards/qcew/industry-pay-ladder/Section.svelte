<script lang="ts">
  import {
    formatCompact,
    formatCount,
    formatDollars,
    formatDollarsShort,
    formatShare,
  } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FAMILIES, HIGH, loadLadder, type Ladder } from "./load";

  const load = loadLadder();

  function takeaway(ladder: Ladder): string {
    const [low, high] = [ladder.industries[0], ladder.industries.at(-1)];
    if (low === undefined || high === undefined) return "";
    const biggest = ladder.industries.reduce((a, b) => (b.jobs > a.jobs ? b : a));
    const place = ladder.industries.indexOf(biggest);
    const rich = ladder.industries.filter((i) => i.pay >= HIGH);
    const richJobs = rich.reduce((s, i) => s + i.jobs, 0);
    const standing =
      place < 5
        ? `the ${["", "second ", "third ", "fourth ", "fifth "][place] ?? ""}lowest paid of ${String(ladder.industries.length)}`
        : `paid more than ${formatShare(place, ladder.industries.length)} of the others`;
    return `Average pay per job runs ${String(Math.round(high.pay / low.pay))}× from ${low.short.toLowerCase()} (${formatDollarsShort(low.pay)}) to ${high.short.toLowerCase()} (${formatDollarsShort(high.pay)}). ${biggest.short}, the biggest industry with ${formatCompact(biggest.jobs)} jobs, ${biggest.short.endsWith("s") ? "are" : "is"} ${standing}; the ${String(rich.length)} industries paying ${formatDollarsShort(HIGH)} or more hold ${formatShare(richJobs, ladder.jobs)} of private jobs between them${richJobs < biggest.jobs ? `, fewer than ${biggest.short.toLowerCase()} alone` : ""}.`;
  }

  /** Where the middle half of private jobs sit, by the pay of their industry. */
  function caption(ladder: Ladder): string {
    const at = (share: number): number => {
      let seen = 0;
      return ladder.industries.find((i) => (seen += i.jobs) >= share * ladder.jobs)?.pay ?? 0;
    };
    return `Half of all private jobs are in industries paying between ${formatDollarsShort(at(0.25))} and ${formatDollarsShort(at(0.75))}. Size says little about pay: big circles sit on every rung, and past ${formatDollarsShort(HIGH)} the bars all but vanish.`;
  }
</script>

<Section
  title="Where the jobs sit on the pay ladder"
  deck="Each circle is a private industry (NAICS 4-digit), placed by its average pay per job on a doubling scale; its area is its number of jobs. The bars above add up the jobs in each step of pay."
  {load}
  what="jobs and pay for every private industry"
  height="640px"
>
  {#snippet children(ladder: Ladder)}
    <p class="text-sm">{takeaway(ladder)}</p>
    <ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
      {#each FAMILIES as f (f.id)}
        <li class="inline-flex items-center gap-1.5">
          <span
            class="inline-block size-2.5 rounded-sm border border-ink"
            style:background-color={f.color}
          ></span>
          {f.label}
        </li>
      {/each}
    </ul>
    <Chart {ladder} />
  {/snippet}
  {#snippet notes(ladder: Ladder)}
    <p class="text-sm text-secondary">{caption(ladder)}</p>
    <p class="text-xs text-secondary">
      {ladder.year}{ladder.preliminary ? " (preliminary)" : ""} annual averages, private employers only,
      nominal dollars. Pay per job is total wages over average jobs, full- and part-time alike, so it
      is not a wage rate. Left out: {formatCompact(ladder.unclassified)} jobs in unclassified establishments.
    </p>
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
