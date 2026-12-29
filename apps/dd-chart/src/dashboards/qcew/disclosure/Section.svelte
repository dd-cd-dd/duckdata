<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatCount, formatShare } from "../format";
  import Loaded from "../Loaded.svelte";
  import TableView from "../TableView.svelte";
  import History from "./History.svelte";
  import Levels from "./Levels.svelte";
  import {
    GEOGRAPHIES,
    GEOGRAPHY_NAMES,
    LEVELS,
    LEVEL_NAMES,
    loadHistory,
    loadLatest,
    type History as HistoryData,
    type Latest,
    type Level,
  } from "./load";

  // The history reads ten times the bytes; asked second, it queues behind the snapshot.
  const latest = loadLatest();
  const history = latest.then(loadHistory, loadHistory);

  let level = $state<Level>("sector");
  const CELLS = palette.categorical[2];
  const JOBS = palette.categorical[0];
  let year = $state("the latest year");
  latest.then(
    (l) => (year = String(l.year)),
    () => undefined,
  );
</script>

<section class="figure space-y-3">
  <Loaded load={latest} what="the cells published in the latest year" height="356px">
    {#snippet head()}
      <header>
        <h2 class="text-lg font-semibold">
          In fine detail many figures are withheld, yet most jobs still show
        </h2>
        <p class="text-sm text-secondary">
          Share of cells (one per area, ownership and industry) that BLS publishes in {year}, and
          the share of all jobs in them. It withholds a cell that could reveal a single employer.
        </p>
      </header>
    {/snippet}
    {#snippet children(l: Latest)}
      <p class="font-chart flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <span
          ><svg width="13" height="13" class="inline-block align-[-1px]" aria-hidden="true"
            ><circle
              cx="6.5"
              cy="6.5"
              r="4.5"
              fill={ink.hollow}
              stroke={CELLS}
              stroke-width="2"
            /></svg
          > Share of cells published</span
        >
        <span
          ><svg width="12" height="12" class="inline-block align-[-1px]" aria-hidden="true"
            ><circle cx="6" cy="6" r="5" fill={JOBS} /></svg
          > Share of jobs in the published cells</span
        >
      </p>
      <Levels latest={l} selected={level} onselect={(v: Level) => (level = v)} />
    {/snippet}
    {#snippet table(l: Latest)}
      <TableView
        summary="{LEVELS.length} levels, {l.year}"
        columns={[
          "Level",
          ...GEOGRAPHIES.flatMap((g) => [`${GEOGRAPHY_NAMES[g]}: cells`, "published", "jobs"]),
        ]}
        rows={LEVELS.map((v) => ({
          key: v,
          cells: [
            LEVEL_NAMES[v].name,
            ...GEOGRAPHIES.flatMap((g) => {
              const c = l.geographies[g][v];
              return [
                formatCount(c.cells),
                formatShare(c.published, c.cells, 1),
                formatShare(c.jobs, c.total, 1),
              ];
            }),
          ],
        }))}
      />
    {/snippet}
  </Loaded>

  <Loaded load={history} what="every year of state cells (about 26 MB)" height="234px">
    {#snippet head()}
      <div class="flex flex-wrap items-baseline gap-x-2">
        <h3 class="axis-title">Share published in the states, every year:</h3>
        <select
          bind:value={level}
          class="rounded border border-axis px-1.5 py-0.5 text-sm"
          aria-label="Aggregation level"
        >
          {#each LEVELS as v (v)}
            <option value={v}>{LEVEL_NAMES[v].name}</option>
          {/each}
        </select>
      </div>
    {/snippet}
    {#snippet children(h: HistoryData)}
      <History history={h} {level} />
    {/snippet}
  </Loaded>
</section>
