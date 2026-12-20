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
</script>

<Section
  title="Many counties have lost jobs even as the nation gained them"
  deck="Change in each county's average number of jobs since {from}: blue is fewer, green more. The bars count the counties in each colour; hatched ones have no match in both years."
  {load}
  what="two years of county job counts"
  height="897px"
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
    <Chart {...shown} mark={marked.state} />
  {/snippet}
  {#snippet table(shown: Shown)}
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
