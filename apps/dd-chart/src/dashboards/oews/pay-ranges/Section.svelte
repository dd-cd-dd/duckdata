<script lang="ts">
  import Choice from "../Choice.svelte";
  import { YEAR, loadOccupations, median, type Occupation, type Occupations } from "../data";
  import FamilyKey from "../FamilyKey.svelte";
  import { formatK } from "../format";
  import Frame from "../Frame.svelte";
  import Chart from "./Chart.svelte";
  import { TOP, select, spread, type Selection } from "./model";

  const load = loadOccupations();
  let selection = $state<Selection>("fields");
  const SELECTIONS: readonly { readonly value: Selection; readonly label: string }[] = [
    { value: "fields", label: "The largest in each major group" },
    { value: "common", label: `The ${String(TOP)} with the most jobs` },
    { value: "paid", label: `The ${String(TOP)} best paid` },
  ];

  /** The spread of the lowest- and highest-paid fifths of all occupations, by median p90/p10. */
  function takeaway(ranges: Occupations): string {
    const byMedian = ranges.detailed.toSorted((a, b) => a.median - b.median);
    const fifth = Math.floor(byMedian.length / 5);
    const typical = (part: readonly Occupation[]) =>
      median(part.map((o) => o.p90 / o.p10)).toFixed(1);
    return `In the lowest-paid fifth of the ${String(byMedian.length)} occupations, the 90th percentile typically earns ${typical(byMedian.slice(0, fifth))} times the 10th; in the best-paid fifth, ${typical(byMedian.slice(-fifth))} times. All jobs together: ${formatK(ranges.all.p10)} to ${formatK(ranges.all.p90)}, ${spread(ranges.all)}.`;
  }

  /**
   * What to look for: how few occupations spread wider than all jobs together, and what explains
   * the odd ones out in a selection.
   */
  function caption(ranges: Occupations, rows: readonly Occupation[]): string {
    const ratio = ranges.all.p90 / ranges.all.p10;
    const wider = ranges.detailed.filter((o) => o.p90 / o.p10 > ratio).length;
    const odd =
      selection === "paid"
        ? " Physicians' 10th percentiles sit far below their medians: residents in training count in the same occupations."
        : rows.some((o) => o.code === "35-3031")
          ? " Waiters are the wide exception low down: tips."
          : "";
    return `The grey row is all jobs together: only ${String(wider)} of the ${String(ranges.detailed.length)} occupations spread wider, so most of the distance between low and high pay lies between occupations, not inside them.${odd} Hover a row, or focus the chart and use the arrow keys, to wash its range down the chart; the occupations it does not reach fade.`;
  }
</script>

<Frame
  title="The spread of pay inside an occupation"
  deck="Each row is an occupation's jobs in May {YEAR}, by annual pay, on a log scale, so equal lengths are equal ratios; rows run from the highest median down."
  {load}
  reading="May {YEAR} wages by occupation"
  height="h-[760px] md:h-[690px]"
>
  {#snippet children(ranges: Occupations)}
    <p class="text-sm">{takeaway(ranges)}</p>
    <Choice label="Show" options={SELECTIONS} bind:value={selection} />
    <FamilyKey />
    <Chart rows={select(ranges, selection)} all={ranges.all} groups={ranges.majors} />
  {/snippet}
  {#snippet notes(ranges: Occupations)}
    <p class="text-sm text-secondary">{caption(ranges, select(ranges, selection))}</p>
    <p class="text-xs text-secondary">
      Percentiles are of jobs, not people, and annual pay is the hourly rate times 2,080 hours, so
      part-time work looks better paid per year than it is.
    </p>
  {/snippet}
</Frame>
