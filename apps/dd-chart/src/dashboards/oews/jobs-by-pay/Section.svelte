<script lang="ts">
  import { YEAR } from "../data";
  import { formatCount, formatDollars, formatJobs, formatK, formatPercent } from "../format";
  import FamilyKey from "../FamilyKey.svelte";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { bandLabel, loadPay, type Pay } from "./load";

  const load = loadPay();
  /** The second cluster of May 2025, from registered nurses up to general managers. */
  const SECOND = { lo: 95_000, hi: 110_000 } as const;

  function takeaway(pay: Pay): string {
    const mode = pay.bands.reduce((a, b) => (b.jobs > a.jobs ? b : a));
    const [first, second] = mode.occupations.toSorted((a, b) => b.jobs - a.jobs);
    const top = pay.occupations
      .toSorted((a, b) => b.jobs - a.jobs)
      .slice(0, 10)
      .reduce((sum, o) => sum + o.jobs, 0);
    return `The ${bandLabel(mode)} band alone holds ${formatJobs(mode.jobs)} of the ${formatJobs(pay.all.jobs)} jobs${first && second ? `, ${formatJobs(first.jobs + second.jobs)} of them ${first.name.toLowerCase()} and ${second.name.toLowerCase()}` : ""}; the ten largest occupations hold ${formatPercent(top / pay.all.jobs)} of all jobs.`;
  }

  function caption(pay: Pay): string {
    const cluster = pay.occupations.filter((o) => o.median >= SECOND.lo && o.median < SECOND.hi);
    const named = cluster
      .toSorted((a, b) => b.jobs - a.jobs)
      .slice(0, 2)
      .map((o) => o.name.toLowerCase());
    const tail = pay.bands.at(0);
    return `Most jobs sit in a few huge occupations at the bottom of the scale; above the median the bars thin out until a second cluster at ${formatK(SECOND.lo)}–${formatK(SECOND.hi).slice(1)} (${formatJobs(cluster.reduce((sum, o) => sum + o.jobs, 0))} jobs, mostly ${named.join(" and ")}).${tail ? ` The ${String(tail.occupations.length)} occupations paid ${formatK(tail.lo)} or more, nearly all physicians, hold ${formatJobs(tail.jobs)} jobs.` : ""}`;
  }
</script>

<Frame
  title="Where the jobs are on the pay scale"
  deck="Every detailed occupation in May {YEAR}, placed in a $5K band by its median annual pay (highest at the top). Each block is one occupation; its length is its number of jobs."
  {load}
  reading="jobs and pay for every occupation"
  height="h-[920px] md:h-[820px]"
>
  {#snippet children(pay: Pay)}
    <p class="text-sm">{takeaway(pay)}</p>
    <FamilyKey />
    <Chart {pay} />
  {/snippet}
  {#snippet notes(pay: Pay)}
    <p class="text-sm text-secondary">{caption(pay)}</p>
    <p class="text-xs text-secondary">
      A median is the middle of an occupation's own pay. The colours are Census's four summary
      groups of the 22 major occupation groups, the same in every chart of occupations below. Left
      out: {pay.hourly.length} occupations paid by the hour with no annual figure ({pay.hourly
        .map((d) => (d.name.split(",")[0] ?? d.name).toLowerCase())
        .join(", ")}; {formatJobs(pay.hourly.reduce((sum, d) => sum + d.jobs, 0))} jobs).
    </p>
    <TableView count={pay.occupations.length} noun="occupations">
      <thead>
        <tr><th>Occupation</th><th class="text-left!">Group</th><th>Jobs</th><th>Median pay</th></tr
        >
      </thead>
      <tbody>
        {#each pay.occupations as o (o.code)}
          <tr>
            <td>{o.name}</td>
            <td class="text-left! whitespace-nowrap text-secondary">{o.family.label}</td>
            <td>{formatCount(o.jobs)}</td>
            <td>{formatDollars(o.median)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
