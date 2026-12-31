<script lang="ts">
  import { formatChange, formatCount, formatShare } from "../format";
  import { marked } from "../marked.svelte";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import Chart from "./Chart.svelte";
  import { FROM_YEARS, loadComparison, type From } from "./load";
  import { buildModel } from "./model";

  let from = $state<From>(2001);
  /** Each span is read once; switching back to one is instant, and the old map stays up meanwhile. */
  const load = $derived(
    loadComparison(from).then((comparison) => ({
      comparison,
      model: buildModel(comparison.counties),
    })),
  );
  type Shown = Awaited<typeof load>;
  const deck = (shown?: Shown) =>
    `Change in each county's average number of jobs${
      shown
        ? `, ${String(shown.comparison.from)} to ${String(shown.comparison.to)}, against ${formatChange(shown.comparison.nation, 0)} for the nation`
        : ""
    }: blue is fewer, green more. Hatched counties lack a figure for one of the years.`;
</script>

<Section
  title="Many counties have lost jobs even as the nation gained them"
  {deck}
  {load}
  what="two years of county job counts"
  height="949px"
>
  {#snippet controls()}
    <fieldset class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <legend class="float-left mr-1 text-secondary">Change</legend>
      {#each FROM_YEARS as year (year)}
        <label class="inline-flex cursor-pointer items-center gap-1.5">
          <input type="radio" class="accent-ink" name="cjc-from" value={year} bind:group={from} />
          Since {year}
        </label>
      {/each}
    </fieldset>
  {/snippet}
  {#snippet children(shown: Shown)}
    <Chart {...shown} />
  {/snippet}
  {#snippet table({ model }: Shown)}
    <TableView
      summary="counties by state"
      columns={["State", "Counties compared", "With fewer jobs", "Median county change"]}
      rows={model.states.map((s) => ({
        key: s.fips,
        strong: s.fips === marked.state,
        cells: [
          s.name,
          formatCount(s.counties),
          s.counties === 0 ? "–" : `${formatCount(s.fewer)} (${formatShare(s.fewer, s.counties)})`,
          s.counties === 0 ? "–" : formatChange(s.median),
        ],
      }))}
    />
  {/snippet}
</Section>
