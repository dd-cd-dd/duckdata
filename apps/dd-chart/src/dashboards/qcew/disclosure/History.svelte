<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, plotly } from "../../../palette";
  import { formatCount, formatShare } from "../format";
  import Tip from "../Tip.svelte";
  import { LEVEL_NAMES, type History, type Level } from "./load";

  // One level's states, every year: the share of cells published (from 2001, the first year whose
  // files keep withheld cells) and the share of jobs in published cells (every year).
  let { history, level }: { history: History; level: Level } = $props();

  const CELLS = plotly.categorical[1];
  const JOBS = plotly.categorical[0];
  /** The first year whose files keep withheld cells as rows; before it they were dropped. */
  const FLAGGED = 2001;
  const EVENTS: readonly { readonly year: number; readonly label: string }[] = [
    { year: 2022, label: "government detail published" },
    { year: 2025, label: "more cells withheld" },
  ];
  const PLOT = 200;
  const [left, right, head, bottom] = [38, 96, 34, 24];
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
  const lo = $derived(
    Math.min(
      0.9,
      Math.floor(
        Math.min(...rows.flatMap((r) => (r.year >= FLAGGED ? [r.cells, r.jobs] : [r.jobs]))) * 10,
      ) / 10,
    ),
  );
  const y = $derived(
    scaleLinear()
      .domain([lo, 1])
      .range([head + PLOT, head]),
  );
  const ticks = $derived(y.ticks(lo >= 0.8 ? 4 : 5));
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

<div bind:clientWidth={width} class="relative">
  {#if width > 0 && end !== undefined}
    {@const endLabels = [
      { v: end.cells, text: `${formatShare(end.c.published, end.c.cells)} of cells`, color: CELLS },
      { v: end.jobs, text: `${formatShare(end.c.jobs, end.c.total)} of jobs`, color: JOBS },
    ]}
    {@const gapY = Math.max(0, 13 - Math.abs(y(end.cells) - y(end.jobs)))}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Year: states' share of {LEVEL_NAMES[level].name} cells and jobs published"
      aria-valuemin={first}
      aria-valuemax={last}
      aria-valuenow={at ?? last}
      class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-[#191919]"
      onpointermove={point}
      onpointerleave={() => (at = undefined)}
      onkeydown={key}
      onfocus={() => (at ??= last)}
      onblur={() => (at = undefined)}
    >
      <!-- Before 2001 a withheld cell is no row at all, so there is no share of cells to count. -->
      <rect
        x={x(first)}
        y={head}
        width={x(FLAGGED - 0.5) - x(first)}
        height={PLOT}
        fill={ink.wash}
      />
      <text x={x(first) + 6} y={head + PLOT - 34} font-size={11} fill={ink.secondary}>
        <tspan x={x(first) + 6}>Before {FLAGGED}, withheld cells</tspan>
        <tspan x={x(first) + 6} dy={13}>were left out of the files:</tspan>
        <tspan x={x(first) + 6} dy={13}>no share of cells to count</tspan>
      </text>
      <g font-size={11} fill={ink.secondary} class="tabular-nums">
        {#each ticks as t (t)}
          <line x1={left} x2={x(last)} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
          <text x={left - 6} y={y(t) + 4} text-anchor="end">{Math.round(t * 100)}%</text>
        {/each}
        {#each rows.filter((r) => r.year % decade === 0 || r.year === last) as r (r.year)}
          <line
            x1={x(r.year)}
            x2={x(r.year)}
            y1={head + PLOT}
            y2={head + PLOT + 4}
            stroke={ink.axis}
          />
          <text x={x(r.year)} y={height - 6} text-anchor="middle">{r.year}</text>
        {/each}
      </g>
      {#each EVENTS.filter((ev) => ev.year >= first && ev.year <= last) as ev, k (ev.year)}
        <line
          x1={x(ev.year - 0.5)}
          x2={x(ev.year - 0.5)}
          y1={head - 4 - k * 13}
          y2={head + PLOT}
          stroke={ink.axis}
        />
        <text
          x={x(ev.year - 0.5) - 4}
          y={head - 6 - k * 13}
          font-size={11}
          fill={ink.secondary}
          text-anchor="end">{ev.year}: {ev.label}</text
        >
      {/each}
      <path d={cellsPath} fill="none" stroke={CELLS} stroke-width={2} stroke-linejoin="round" />
      <path d={jobsPath} fill="none" stroke={JOBS} stroke-width={2} stroke-linejoin="round" />
      {#each endLabels as l, k (l.text)}
        <text
          x={x(last) + 8}
          y={y(l.v) + 4 + (l.v >= (endLabels[1 - k]?.v ?? 0) ? -gapY / 2 : gapY / 2)}
          font-size={11}
          fill={ink.primary}
          class="tabular-nums">{l.text}</text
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
            <circle
              cx={x(r.year)}
              cy={y(r.cells)}
              r={4}
              fill={CELLS}
              stroke={ink.surface}
              stroke-width={2}
            />
          {/if}
          <circle
            cx={x(r.year)}
            cy={y(r.jobs)}
            r={4}
            fill={JOBS}
            stroke={ink.surface}
            stroke-width={2}
          />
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
          : undefined}
        left={cx > width / 2 ? cx - 268 : cx + 12}
        top={32}
      />
    {/if}
  {/if}
</div>
