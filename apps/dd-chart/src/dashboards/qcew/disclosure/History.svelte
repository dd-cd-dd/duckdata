<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatShare } from "../format";
  import Tip from "../Tip.svelte";
  import { LEVEL_NAMES, type History, type Level } from "./load";

  // One level's states, every year: the share of cells published (from 2001, the first year whose
  // files keep withheld cells) and the share of jobs in published cells (every year).
  let { history, level }: { history: History; level: Level } = $props();

  const CELLS = palette.categorical[2];
  const JOBS = palette.categorical[0];
  /** The first year whose files keep withheld cells as rows; before it they were dropped. */
  const FLAGGED = 2001;
  /** What changed in the publishing itself, for the tooltip. */
  const CHANGED: Readonly<Record<number, string>> = {
    2022: "From 2022 BLS publishes government detail.",
    2025: "From 2025 BLS withholds more cells.",
  };
  const PLOT = 200;
  const [left, right, head, bottom] = [42, 44, 10, 24];
  let width = $state(0);
  const height = head + PLOT + bottom;
  const rows = $derived(
    history.years.map(({ year, levels }) => {
      const c = levels[level];
      return { year, c, cells: c.published / c.cells, jobs: c.jobs / c.total };
    }),
  );
  const first = $derived(rows[0]?.year ?? FLAGGED);
  const last = $derived(rows.at(-1)?.year ?? FLAGGED);
  const x = $derived(
    scaleLinear()
      .domain([first, last])
      .range([left, Math.max(left + 1, width - right)]),
  );
  /** The foot of the scale: a round tenth from 80%, a round fifth lower down, so the ticks land on it. */
  const lo = $derived.by(() => {
    const min = Math.min(
      ...rows.flatMap((r) => (r.year >= FLAGGED ? [r.cells, r.jobs] : [r.jobs])),
    );
    return min >= 0.8 ? Math.min(0.9, Math.floor(min * 10) / 10) : Math.floor(min * 5) / 5;
  });
  const y = $derived(
    scaleLinear()
      .domain([lo, 1])
      .range([head + PLOT, head]),
  );
  const ticks = $derived(y.ticks(4));
  const line = (points: readonly { year: number; v: number }[]) =>
    points
      .map((p, k) => `${k === 0 ? "M" : "L"}${x(p.year).toFixed(1)},${y(p.v).toFixed(1)}`)
      .join("");
  const cellsPath = $derived(
    line(rows.filter((r) => r.year >= FLAGGED).map((r) => ({ year: r.year, v: r.cells }))),
  );
  const jobsPath = $derived(line(rows.map((r) => ({ year: r.year, v: r.jobs }))));
  const end = $derived(rows.at(-1));
  const decade = $derived(width >= 560 ? 5 : 10);

  let at = $state<number | undefined>(undefined);
  function point(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const year = Math.round(x.invert(e.clientX - e.currentTarget.getBoundingClientRect().left));
    at = Math.max(first, Math.min(last, year));
  }
  function key(e: KeyboardEvent) {
    const from = at ?? last;
    const steps: Readonly<Record<string, number>> = {
      ArrowLeft: from - 1,
      ArrowRight: from + 1,
      Home: first,
      End: last,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    at = Math.max(first, Math.min(last, to));
  }
</script>

<div bind:clientWidth={width} class="font-chart relative">
  {#if width > 0 && end !== undefined}
    {@const endLabels = [
      { v: end.cells, text: "Cells" },
      { v: end.jobs, text: "Jobs" },
    ]}
    {@const upper = end.cells > end.jobs ? 0 : 1}
    {@const gapY = Math.max(0, 14 - Math.abs(y(end.cells) - y(end.jobs)))}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Year: states' share of {LEVEL_NAMES[level].name} cells and jobs published"
      aria-valuemin={first}
      aria-valuemax={last}
      aria-valuenow={at ?? last}
      class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      onpointermove={point}
      onpointerleave={() => (at = undefined)}
      onkeydown={key}
      onfocus={() => (at ??= last)}
      onblur={() => (at = undefined)}
    >
      {#each ticks as t (t)}
        <text x={left - 6} y={y(t) + 4} text-anchor="end" class="tick">{Math.round(t * 100)}%</text>
      {/each}
      {#each rows.filter((r) => r.year % decade === 0) as r (r.year)}
        <line
          x1={x(r.year)}
          x2={x(r.year)}
          y1={head + PLOT}
          y2={head + PLOT + 4}
          stroke={ink.axis}
        />
        <text x={x(r.year)} y={height - 4} text-anchor="middle" class="tick">{r.year}</text>
      {/each}
      {#each [{ d: cellsPath, color: CELLS }, { d: jobsPath, color: JOBS }] as l (l.color)}
        <path d={l.d} fill="none" stroke={l.color} stroke-width={2.5} stroke-linejoin="round" />
      {/each}
      {#each endLabels as l, k (l.text)}
        <text
          x={x(last) + 8}
          y={y(l.v) + 4 + (k === upper ? -gapY / 2 : gapY / 2)}
          class="mark-label"
          fill={ink.primary}>{l.text}</text
        >
      {/each}
      {#if at !== undefined}
        {@const r = rows.find((row) => row.year === at)}
        {#if r !== undefined}
          <line
            x1={x(r.year)}
            x2={x(r.year)}
            y1={head}
            y2={head + PLOT}
            stroke={ink.primary}
            stroke-opacity={0.35}
          />
          {#if r.year >= FLAGGED}
            <circle cx={x(r.year)} cy={y(r.cells)} r={4} fill={CELLS} />
          {/if}
          <circle cx={x(r.year)} cy={y(r.jobs)} r={4} fill={JOBS} />
        {/if}
      {/if}
    </svg>
  {/if}

  {#if at !== undefined}
    {@const r = rows.find((row) => row.year === at)}
    {#if r !== undefined}
      {@const cx = x(r.year)}
      <Tip
        title="States · {LEVEL_NAMES[level].name}, {r.year}"
        facts={[
          { label: "Cells in the files", value: formatCount(r.c.cells) },
          {
            label: "Published",
            value:
              r.year >= FLAGGED
                ? `${formatCount(r.c.published)} (${formatShare(r.c.published, r.c.cells, 1)})`
                : "all present",
          },
          { label: "Jobs in published cells", value: formatShare(r.c.jobs, r.c.total, 1) },
        ]}
        note={r.year < FLAGGED
          ? `Before ${String(FLAGGED)} a withheld cell is simply absent, so every cell present is published.`
          : CHANGED[r.year]}
        left={cx > width / 2 ? cx - 268 : cx + 12}
        top={32}
      />
    {/if}
  {/if}
</div>
