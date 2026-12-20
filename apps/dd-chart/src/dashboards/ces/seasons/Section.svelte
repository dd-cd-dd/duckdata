<script lang="ts">
  import { MONTHS, formatChange, formatJobs, formatPoints } from "../format";
  import Frame from "../Frame.svelte";
  import RadioGroup from "../RadioGroup.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { ERAS, formatWindow, label, loadSeasons, type Era, type Seasons } from "./model";

  let era = $state<Era>("recent");
  const load = $derived(loadSeasons(era));

  /** Lower-case the first letter, except of a proper name like Federal. */
  const lower = (text: string): string =>
    text === "Federal" ? text : `${text.slice(0, 1).toLowerCase()}${text.slice(1)}`;

  /**
   * The whole economy's yearly swing against a typical month's change in the adjusted count, then
   * the rows that swing most in proportion and in jobs.
   */
  function takeaway(s: Seasons): string {
    const t = s.total;
    const all = [...s.bigger, ...s.smaller];
    const share = all.toSorted((a, b) => b.swing - a.swing)[0];
    const jobs = all.toSorted((a, b) => b.swingJobs - a.swingJobs)[0];
    const lo = t.months[t.low]?.gap ?? 0;
    const hi = t.months[t.high]?.gap ?? 0;
    const rows =
      share === undefined || jobs === undefined
        ? ""
        : share === jobs
          ? ` ${label(share)} swings most, ${formatPoints(share.swing)} and ${formatJobs(share.swingJobs)} jobs from ${MONTHS[share.low] ?? ""} to ${MONTHS[share.high] ?? ""}.`
          : ` ${label(share)} swings most in proportion, ${formatPoints(share.swing)} from ${MONTHS[share.low] ?? ""} to ${MONTHS[share.high] ?? ""}; ${lower(label(jobs))} moves the most jobs, ${formatJobs(jobs.swingJobs)} between ${MONTHS[jobs.low] ?? ""} and ${MONTHS[jobs.high] ?? ""}.`;
    return `In ${formatWindow(s)}, unadjusted payrolls ran ${formatChange(lo)} against the adjusted count in ${MONTHS[t.low] ?? ""} and ${formatChange(hi)} in ${MONTHS[t.high] ?? ""}: a swing of ${formatJobs(t.swingJobs)} jobs every year, ${String(Math.round(t.swingJobs / s.typicalChange))} times the ${formatJobs(s.typicalChange)} the adjusted count moves in a typical month.${rows}`;
  }
</script>

<Frame
  title="The seasons of work: what seasonal adjustment removes"
  deck="BLS publishes nearly every series twice, as counted and seasonally adjusted. Each cell is how far the counted jobs sit above (green) or below (blue) the adjusted ones in that calendar month, averaged over the years chosen: the pattern adjustment takes out."
  {load}
  what="monthly employment, both adjustments"
  height="800px"
  {takeaway}
>
  {#snippet controls()}
    <RadioGroup label="Years" options={ERAS} bind:value={era} />
  {/snippet}
  {#snippet children(seasons: Seasons)}
    <Chart {seasons} />
  {/snippet}
  {#snippet notes(seasons: Seasons)}
    {@const all = [seasons.total, ...seasons.bigger, ...seasons.smaller]}
    <p class="text-sm text-secondary">
      The rows add up to total nonfarm. Those that peak in summer (building, recreation, hotels)
      come first, then December's (shops, delivery), then the school year's, which empties in July.
      The bars on the right are each row's swing in jobs, from its lowest month to its highest.
    </p>
    <TableView
      summary="{all.length} rows"
      columns={[
        `${formatWindow(seasons)}, unadjusted against adjusted`,
        ...MONTHS.map((m) => m.slice(0, 3)),
        "Swing",
        "Swing, jobs",
      ]}
      rows={all.map((s) => ({
        key: s.code,
        cells: [
          label(s),
          ...s.months.map((m) => formatChange(m.gap)),
          formatPoints(s.swing),
          formatJobs(s.swingJobs),
        ],
      }))}
    />
  {/snippet}
</Frame>
