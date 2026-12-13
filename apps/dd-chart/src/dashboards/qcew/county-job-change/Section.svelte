<script lang="ts">
  import { formatChange, formatCount, formatShare } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FROM_YEARS, loadAtlas, loadComparison, type From } from "./load";
  import { buildModel } from "./model";

  let from = $state<From>(2001);
  /** Each span is read once; switching back to one is instant, and the old map stays up meanwhile. */
  const load = $derived(
    Promise.all([loadAtlas(), loadComparison(from)]).then(([atlas, comparison]) => ({
      atlas,
      comparison,
      model: buildModel(comparison),
    })),
  );
  type Shown = Awaited<typeof load>;

  function takeaway({ comparison: c, model: m }: Shown): string {
    const nation = c.nation.to / c.nation.from - 1;
    return `Jobs nationally ${nation >= 0 ? "rose" : "fell"} ${formatChange(Math.abs(nation)).replace("+", "")} from ${String(c.from)} to ${String(c.to)}, yet ${formatShare(m.fewer, m.counted.length)} of counties (${formatCount(m.fewer)} of ${formatCount(m.counted.length)}) have fewer jobs than in ${String(c.from)}.`;
  }

  function caption({ comparison: c, model: m }: Shown): string {
    const jobs = (list: Shown["model"]["counted"]) =>
      list.reduce((sum, { county }) => sum + (county.to.kind === "jobs" ? county.to.jobs : 0), 0);
    const held = formatShare(jobs(m.counted.filter((k) => k.change < 0)), jobs(m.counted));
    const [most, next, , least] = m.regions;
    const regions =
      most && next && least
        ? `The losses cluster: ${formatShare(most.fewer, most.counties)} of counties in the ${most.name} and ${formatShare(next.fewer, next.counties)} in the ${next.name} have fewer jobs, against ${formatShare(least.fewer, least.counties)} in the ${least.name}. `
        : "";
    const mine = m.states.find((s) => s.fips === marked.state);
    return `${regions}Together the counties with fewer jobs hold ${held} of the jobs of ${String(c.to)}.${mine === undefined ? "" : ` Outlined: ${mine.name}, the state marked above, where ${formatCount(mine.fewer)} of ${formatCount(mine.counties)} counties have fewer jobs.`}`;
  }
</script>

<Section
  title="Where the jobs went: county job change on a map"
  deck="Each county is coloured by the change in its average number of jobs between two years: pink for fewer, green for more, darker for a bigger change. The bars below count the counties in each colour."
  {load}
  what="two years of county job counts"
  height="1000px"
>
  {#snippet controls()}
    <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <legend class="float-left mr-1 text-[#666]">Change</legend>
      {#each FROM_YEARS as year (year)}
        <label class="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="radio"
            class="accent-[#191919]"
            name="cjc-from"
            value={year}
            bind:group={from}
          />
          Since {year}
        </label>
      {/each}
    </fieldset>
  {/snippet}
  {#snippet children(shown: Shown)}
    <p class="text-sm">{takeaway(shown)}</p>
    <Chart {...shown} mark={marked.state} />
    <p class="text-sm text-[#666]">{caption(shown)}</p>
    <p class="text-xs text-[#666]">
      County annual averages of jobs covered by unemployment insurance, all employers. Hatched: no
      comparable county ({shown.model.without.length}), among them Connecticut, which reports
      planning regions instead of counties from 2024. Where a county code changed but its land did
      not, the old and new codes are joined.
    </p>
    <TableView
      summary="counties by state"
      columns={["State", "Counties", "With fewer jobs", "Median county change"]}
      rows={shown.model.states.map((s) => ({
        key: s.fips,
        strong: s.fips === marked.state,
        cells: [
          s.name,
          formatCount(s.counties),
          `${formatCount(s.fewer)} (${formatShare(s.fewer, s.counties)})`,
          formatChange(s.median),
        ],
      }))}
    />
  {/snippet}
</Section>
