<script lang="ts">
  import { formatChange, formatCompact } from "../format";
  import Section from "../Section.svelte";
  import TableView from "../TableView.svelte";
  import { BAND, JOBS, formatSize, loadSizes, type Pair, type Sizes } from "./load";
  import Panel from "./Panel.svelte";

  const load = loadSizes();
  /** The year under the pointer in any panel; every panel shows it. */
  let at = $state<number | undefined>(undefined);
  let gridWidth = $state(0);
  /** Panels per row: as many as keep each at least about 210px wide. */
  const cols = $derived(Math.max(2, Math.min(5, Math.floor((gridWidth + 16) / 226))));

  const size = (p: Pair, i: number) => (p.jobs[i] ?? 0) / (p.establishments[i] ?? 1);
  /** The index range of a set of pairs, padded a little, for a shared log scale. */
  function span(pairs: readonly Pair[]): readonly [number, number] {
    const all = pairs.flatMap((p) => [...p.establishmentsIndex, ...p.jobsIndex]);
    return [Math.min(...all) / 1.08, Math.max(...all) * 1.08];
  }
</script>

<Section
  title="Workplaces have multiplied faster than jobs, so the average one has shrunk"
  deck="Establishments (a shop, an office, a plant) in black and the jobs in them in blue, each as an index of 1990 on a log scale."
  {load}
  what="36 years of national establishment counts"
  height="836px"
>
  {#snippet children(sizes: Sizes)}
    {@const { years, total, sectors } = sizes}
    <div class="font-chart mark-label flex flex-wrap items-center gap-x-5 gap-y-1 text-secondary">
      <span class="flex items-center gap-1.5"
        ><span class="inline-block h-2.5 w-4 rounded-sm bg-ink" style:opacity={BAND.smaller}
        ></span>Workplaces got smaller</span
      >
      <span class="flex items-center gap-1.5"
        ><span
          class="inline-block h-2.5 w-4 rounded-sm"
          style:background-color={JOBS}
          style:opacity={BAND.bigger}
        ></span>Got bigger</span
      >
    </div>
    <div class="font-chart">
      <p class="axis-title">
        {at === undefined
          ? `All employers, private and public (${String(years[0] ?? "")} = 100)`
          : `All employers, ${String(years[at] ?? "")}: ${formatSize(size(total, at))} jobs per workplace`}
      </p>
      <Panel pair={total} {years} domain={span([total])} height={220} big bind:at />
    </div>
    <p class="font-chart axis-title">Private sectors, most shrunk first</p>
    {@const domain = span(sectors)}
    <div
      bind:clientWidth={gridWidth}
      class="font-chart grid gap-x-4 gap-y-3"
      style:grid-template-columns="repeat({cols}, minmax(0, 1fr))"
    >
      {#each sectors as p, k (p.code)}
        <div>
          <p class="flex items-baseline justify-between gap-2">
            <span class="axis-title truncate" title={p.full}>{p.name}</span>
            {#if at !== undefined}
              <span class="mark-label text-secondary tabular-nums">{formatSize(size(p, at))}</span>
            {/if}
          </p>
          <Panel
            pair={p}
            {years}
            {domain}
            height={k + cols >= sectors.length ? 108 : 92}
            axis={k % cols === 0}
            dates={k + cols >= sectors.length}
            bind:at
          />
        </div>
      {/each}
    </div>
  {/snippet}
  {#snippet table(sizes: Sizes)}
    {@const { years, total, sectors } = sizes}
    {@const n = years.length}
    {@const [first, latest] = [String(years[0] ?? ""), String(years[n - 1] ?? "")]}
    <TableView
      summary="{sectors.length + 1} rows; * linked across the 2013 reclassification"
      columns={[
        "Industry",
        `Establishments ${first}`,
        latest,
        `Jobs ${first}`,
        latest,
        `Jobs per workplace ${first}`,
        latest,
        "Change",
      ]}
      rows={[total, ...sectors].map((p) => ({
        key: p.code,
        cells: [
          p.code === "10" ? "All employers" : p.full,
          formatCompact(p.establishments[0] ?? 0),
          formatCompact(p.establishments[n - 1] ?? 0),
          formatCompact(p.jobs[0] ?? 0),
          formatCompact(p.jobs[n - 1] ?? 0),
          formatSize(size(p, 0)),
          formatSize(size(p, n - 1)),
          `${formatChange(p.change - 1, 0)}${p.breaks.length > 0 ? "*" : ""}`,
        ],
      }))}
    />
  {/snippet}
</Section>
