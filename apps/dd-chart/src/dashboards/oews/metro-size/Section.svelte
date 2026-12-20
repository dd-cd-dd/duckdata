<script lang="ts">
  import { YEAR } from "../data";
  import { formatCount, formatDollars, formatTimes } from "../format";
  import Frame from "../Frame.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { fitted, loadSize, perTenfold, type Size } from "./load";

  const load = loadSize();
  let pointed = $state("");

  /** The fan in one sentence, from the fitted lines: what ten times the jobs adds at each level. */
  function takeaway(size: Size): string {
    const [p90, median, p10] = size.fits;
    if (p90 === undefined || median === undefined || p10 === undefined) return "";
    const ratio = (jobs: number) => (fitted(p90, jobs) / fitted(p10, jobs)).toFixed(1);
    return `Ten times the jobs goes with ${perTenfold(p10)} pay at the 10th percentile, ${perTenfold(median)} at the median and ${perTenfold(p90)} at the 90th, so the 90th percentile's lead over the 10th widens from ${ratio(30_000)} times in a metro of 30,000 jobs to ${ratio(3_000_000)} times in one of 3 million.`;
  }
</script>

<Frame
  title="Bigger places pay more, mostly at the top"
  deck="Every metro and non-metro area in May {YEAR}, placed by its number of jobs, three times over: the pay of its 10th-percentile, median and 90th-percentile worker across all occupations. Both axes are log scales; the lines are fitted over the metros."
  {load}
  reading="pay and jobs for every area"
  height="h-[760px] md:h-[670px]"
>
  {#snippet children(size: Size)}
    <p class="text-sm">{takeaway(size)}</p>
    <ul class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
      <li class="inline-flex items-center gap-1.5 text-secondary">
        <span class="on-black grid size-4 place-items-center rounded-sm p-0"
          ><span class="size-2 rounded-full border border-mixed"></span></span
        >
        Non-metro area
      </li>
      <li class="inline-flex items-center gap-1.5 text-secondary">
        <span class="on-black grid size-4 place-items-center rounded-sm p-0"
          ><span class="size-2 rounded-full bg-mixed"></span></span
        >
        Puerto Rico, Guam, Virgin Islands
      </li>
    </ul>
    <Chart {size} bind:pointed />
  {/snippet}
  {#snippet notes(size: Size)}
    <p class="text-sm text-secondary">
      The three clouds fan apart to the right: the 90th-percentile line climbs more than twice as
      steeply as the 10th, so the biggest metros are both better paid and more unequal (the brackets
      measure the gap between the lines). Non-metro areas (hollow) follow no such slope; their size
      is only how BLS grouped rural counties.
    </p>
    <p class="text-xs text-secondary">
      Wage-and-salary jobs (no self-employed), not population; nominal pay, with no allowance for
      local prices, so this is pay, not living standards. Lines are least-squares fits of log pay on
      log jobs over the {formatCount(size.areas.filter((a) => a.kind === "metro").length)} metros outside
      Puerto Rico, whose six metros sit far below the rest (their 10th percentile is Puerto Rico's $10.50
      minimum wage, $21,840 a year) and are drawn grey with the other territories.
    </p>
    <TableView count={size.areas.length} noun="areas">
      <thead>
        <tr>
          <th>Area</th>
          <th>Jobs</th>
          <th>10th</th>
          <th>Median</th>
          <th>90th</th>
          <th>90th ÷ 10th</th>
        </tr>
      </thead>
      <tbody>
        {#each size.areas as a (a.code)}
          <tr
            class={a.code === pointed ? "bg-track" : ""}
            onpointerenter={() => (pointed = a.code)}
            onpointerleave={() => (pointed = "")}
          >
            <td>
              {a.name}{#if a.kind !== "metro"}<span class="text-secondary">
                  · {a.kind === "nonmetro" ? "non-metro" : "territory"}</span
                >{/if}
            </td>
            <td>{formatCount(a.jobs)}</td>
            <td>{formatDollars(a.p10)}</td>
            <td>{formatDollars(a.median)}</td>
            <td>{formatDollars(a.p90)}</td>
            <td>{formatTimes(a.p90 / a.p10)}</td>
          </tr>
        {/each}
      </tbody>
    </TableView>
  {/snippet}
</Frame>
