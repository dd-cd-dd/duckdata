<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatCount, formatShare } from "../format";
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

  function takeaway(l: Latest): string {
    const c = l.geographies.county.naics6;
    const s = l.geographies.state.naics6;
    const n = l.geographies.national.naics6;
    return `In ${String(l.year)} only ${formatShare(c.published, c.cells)} of the ${formatCompact(c.cells)} county cells at six-digit industry detail are published, yet they hold ${formatShare(c.jobs, c.total)} of county jobs: a withheld cell averages ${formatCompact((c.total - c.jobs) / (c.cells - c.published))} jobs, a published one ${formatCompact(c.jobs / c.published)}. States publish ${formatShare(s.published, s.cells)} of the same detail, the nation ${formatShare(n.published, n.cells)}.`;
  }

  function story(h: HistoryData, at: Level): string {
    const share = (year: number) => {
      const c = h.years.find((y) => y.year === year)?.levels[at];
      return c === undefined ? "" : formatShare(c.published, c.cells);
    };
    const last = h.years.at(-1)?.year ?? 0;
    const name = LEVEL_NAMES[at].name.startsWith("NAICS")
      ? LEVEL_NAMES[at].name
      : LEVEL_NAMES[at].name.toLowerCase();
    if (at === "total") return "Every state's total is published in every year.";
    return `States published ${share(2021)} of ${name} cells in 2021 and ${share(2022)} in 2022, when state and local government detail opened up; ${share(last - 1)} in ${String(last - 1)}, then ${share(last)} in ${String(last)}.`;
  }
</script>

<section class="figure space-y-3">
  <Loaded load={latest} what="the cells published in the latest year" height="400px">
    {#snippet head()}
      <header>
        <h2 class="text-lg font-semibold">How much of the detail can you actually see?</h2>
        <p class="text-sm text-secondary">
          Each row cuts the same jobs into finer cells, one per area, ownership and industry. BLS
          withholds a cell's employment and pay when they could reveal a single employer.
        </p>
      </header>
    {/snippet}
    {#snippet children(l: Latest)}
      <p class="text-sm">{takeaway(l)}</p>
      <p class="font-chart flex flex-wrap gap-x-5 gap-y-1 text-sm">
        <span
          ><svg width="13" height="13" class="inline-block align-[-1px]" aria-hidden="true"
            ><circle
              cx="6.5"
              cy="6.5"
              r="4.5"
              fill={ink.light}
              stroke={ink.primary}
              stroke-width="3.5"
            /><circle cx="6.5" cy="6.5" r="4.5" fill="none" stroke={CELLS} stroke-width="2" /></svg
          > Share of cells published</span
        >
        <span
          ><svg width="12" height="12" class="inline-block align-[-1px]" aria-hidden="true"
            ><circle cx="6" cy="6" r="5" fill={JOBS} stroke={ink.primary} /></svg
          > Share of jobs in the published cells</span
        >
      </p>
      <Levels latest={l} selected={level} onselect={(v: Level) => (level = v)} />
    {/snippet}
    {#snippet notes(l: Latest)}
      <p class="text-sm text-secondary">
        The further down and the further right, the fewer cells survive, but the jobs mostly do: the
        cells withheld are the small ones. Hover a row for its counts; click one to follow it
        through time below.
      </p>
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

  <Loaded load={history} what="every year of state cells (about 26 MB)" height="300px">
    {#snippet head()}
      <div class="flex flex-wrap items-baseline gap-x-2">
        <h3 class="text-sm font-semibold">States, every year:</h3>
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
    {#snippet notes(h: HistoryData)}
      <p class="min-h-10 text-sm text-secondary">{story(h, level)}</p>
    {/snippet}
  </Loaded>
  <p class="text-xs text-secondary">
    Annual averages. A cell is published when its average employment is; BLS also withholds safe
    cells that would reveal a withheld neighbour by subtraction. Jobs are the published cells'
    employment over the area type's total row. Puerto Rico and the Virgin Islands are left out;
    county cells include each state's unknown-county row.
  </p>
</section>
