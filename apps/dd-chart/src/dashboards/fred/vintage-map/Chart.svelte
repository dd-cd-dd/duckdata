<script lang="ts">
  // The whole observations table as one map: publication month across, the quarter each row is
  // about up the side, colour the number of rows (log). First-vintage rows, whose date is only
  // when the archive began tracking a series, are grey underneath. Margins count rows by month
  // (top) and by quarter (right). Hover or arrow keys read one square.
  import chroma from "chroma-js";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { dark } from "../../../scheme";
  import { formatCompact, formatCount, formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { FIRST_MONTH, FIRST_QUARTER, type Release } from "./load";
  import { RELEASES, formatQuarter, sum, type Counts, type Grid, type Show } from "./model";

  let { grid, show }: { grid: Grid; show: Show } = $props();

  // Few rows pale, many dark blue: from where the ramp clears the background to short of its black end.
  const RAMP = [0.25, 0.5, 0.75, 1, 1.25].map(palette.sequential.continuous);
  const { figure_background, marker_color } = $derived(dark.current ? palette.dark : palette);
  /** A neutral as hex, since a canvas cannot read the CSS variables of `ink`. */
  const WALL = $derived(chroma.mix(figure_background, marker_color, 0.25, "rgb").hex());
  // The margins are counts, not the colour scale: the marker's for dated rows, the wall grey on top.
  const BAR = $derived(marker_color);

  let width = $state(0);
  const narrow = $derived(width < 720);
  const pad = $derived({ left: 36, right: narrow ? 44 : 76, top: 76, bottom: 46 });
  const plotW = $derived(Math.max(0, width - pad.left - pad.right));
  const plotH = $derived(Math.round(Math.min(540, Math.max(360, plotW * 0.48))));
  const height = $derived(pad.top + plotH + pad.bottom);
  /** Height of the top margin's bars and width of the side margin's. */
  const TOP = 42;
  const SIDE = $derived(pad.right - 18);

  // Square edges: month m spans x(m) to x(m + 1); quarter q spans y(q + 1) to y(q).
  const x = $derived(
    scaleLinear()
      .domain([FIRST_MONTH, grid.lastMonth + 1])
      .range([0, plotW]),
  );
  const y = $derived(
    scaleLinear()
      .domain([FIRST_QUARTER, grid.lastQuarter + 1])
      .range([plotH, 0]),
  );

  // One colour scale for every view, so picking a release only takes squares away.
  const most = $derived(Math.max(1, ...grid.spots.map((s) => sum(s.dated, "all"))));
  const tint = $derived(
    scaleLog<string>()
      .domain(RAMP.map((_, i) => most ** (i / (RAMP.length - 1))))
      .range(RAMP)
      .clamp(true),
  );
  const legendTicks = $derived([1, 10, 100, 1000, 10_000, 100_000].filter((t) => t <= most));

  // The margins rescale to the view. A month more than twice the next biggest (the day thousands
  // of Z.1 series entered the archive) would flatten every other bar, so the scale stops at the
  // runner-up and that one bar is drawn broken, its count printed on it.
  const total = (c: Counts) => sum(c.dated, show) + sum(c.walls, show);
  const monthScale = $derived.by(() => {
    const [first = 1, second = 1] = [...grid.months.values()].map(total).toSorted((a, b) => b - a);
    return first > 2 * second
      ? { peak: second, broken: first }
      : { peak: Math.max(1, first), broken: 0 };
  });
  const brokenMonth = $derived(
    monthScale.broken === 0
      ? undefined
      : [...grid.months].find(([, c]) => total(c) === monthScale.broken)?.[0],
  );
  /** The margins' one tick: the largest 1, 2 or 5 times a power of ten that fits. */
  function round(peak: number): number {
    const unit = 10 ** Math.floor(Math.log10(peak));
    return unit * (peak >= 5 * unit ? 5 : peak >= 2 * unit ? 2 : 1);
  }
  const peakQuarter = $derived(Math.max(1, ...[...grid.quarters.values()].map(total)));

  let canvas = $state.raw<HTMLCanvasElement>();
  $effect(() => {
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || plotW <= 0) return;
    const dpr = devicePixelRatio;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    ctx.translate(pad.left, pad.top);
    // Snapped to whole pixels so neighbouring squares neither overlap nor leave hairline seams.
    const rect = (x0: number, y0: number, x1: number, y1: number) => {
      const [a, b] = [Math.round(x0), Math.round(y0)];
      ctx.fillRect(a, b, Math.max(1, Math.round(x1) - a), Math.max(1, Math.round(y1) - b));
    };
    ctx.fillStyle = WALL;
    for (const s of grid.spots)
      if (sum(s.walls, show) > 0) rect(x(s.month), y(s.quarter + 1), x(s.month + 1), y(s.quarter));
    for (const s of grid.spots) {
      const n = sum(s.dated, show);
      if (n === 0) continue;
      ctx.fillStyle = tint(n);
      rect(x(s.month), y(s.quarter + 1), x(s.month + 1), y(s.quarter));
    }
    // Margins: dated rows, with first-vintage walls stacked on in grey; a 1px gap between bars.
    for (const [month, c] of grid.months) {
      const [d, w] = [sum(c.dated, show), sum(c.walls, show)];
      const scale = TOP / monthScale.peak;
      const hd = Math.min(TOP, d * scale);
      const hw = Math.min(TOP - hd, w * scale);
      const x1 = Math.max(x(month) + 1, x(month + 1) - 1);
      ctx.fillStyle = BAR;
      rect(x(month), -4 - hd, x1, -4);
      ctx.fillStyle = WALL;
      rect(x(month), -4 - hd - hw, x1, -4 - hd);
    }
    for (const [quarter, c] of grid.quarters) {
      const [d, w] = [sum(c.dated, show), sum(c.walls, show)];
      const wd = (d / peakQuarter) * SIDE;
      const ww = (w / peakQuarter) * SIDE;
      ctx.fillStyle = BAR;
      rect(plotW + 4, y(quarter + 1), plotW + 4 + wd, y(quarter));
      ctx.fillStyle = WALL;
      rect(plotW + 4 + wd, y(quarter + 1), plotW + 4 + wd + ww, y(quarter));
    }
    // The broken bar: a notch two thirds of the way up.
    if (brokenMonth !== undefined)
      ctx.clearRect(
        x(brokenMonth) - 1,
        -4 - TOP * 0.66,
        x(brokenMonth + 1) - x(brokenMonth) + 2,
        3,
      );
  });

  const yearTicks = $derived.by(() => {
    const [first, last] = [FIRST_MONTH / 12, Math.floor(grid.lastMonth / 12)];
    const step = plotW < 560 ? 5 : 2;
    return Array.from(
      { length: Math.floor((last - first) / step) + 1 },
      (_, i) => first + i * step,
    );
  });
  const periodTicks = $derived.by(() => {
    const [first, last] = [Math.ceil(FIRST_QUARTER / 40) * 10, Math.floor(grid.lastQuarter / 4)];
    return Array.from({ length: Math.floor((last - first) / 10) + 1 }, (_, i) => first + i * 10);
  });

  const index = $derived(new Map(grid.spots.map((s) => [s.month * 100_000 + s.quarter, s])));
  let cursor = $state<{ month: number; quarter: number }>();
  const spot = $derived(cursor && index.get(cursor.month * 100_000 + cursor.quarter));

  function locate(px: number, py: number): { month: number; quarter: number } | undefined {
    if (px < 0 || px >= plotW || py < 0 || py >= plotH) return undefined;
    return { month: Math.floor(x.invert(px)), quarter: Math.floor(y.invert(py)) };
  }

  const STEPS: Partial<Record<string, readonly [number, number]>> = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, 1],
    ArrowDown: [0, -1],
  };
  function onkeydown(e: KeyboardEvent) {
    const step = STEPS[e.key];
    if (step === undefined) return;
    e.preventDefault();
    // Shift moves a year at a time.
    const [dm, dq] = e.shiftKey ? [step[0] * 12, step[1] * 4] : step;
    const at = cursor ?? { month: grid.lastMonth, quarter: grid.lastQuarter - 4 };
    cursor = {
      month: Math.max(FIRST_MONTH, Math.min(grid.lastMonth, at.month + dm)),
      quarter: Math.max(FIRST_QUARTER, Math.min(grid.lastQuarter, at.quarter + dq)),
    };
  }

  /** Whole years from the start of the quarter to the month it was published, for the tooltip. */
  function lag(month: number, quarter: number): string {
    const months = month - quarter * 3;
    if (months < 0) return "published before the quarter began";
    if (months < 12) return "published within a year of the quarter's start";
    const years = Math.floor(months / 12);
    return `published ${String(years)} ${years === 1 ? "year" : "years"} after the quarter began`;
  }
  const listed = (by: Readonly<Record<Release, number>>) =>
    RELEASES.filter((r) => (show === "all" || show === r) && by[r] > 0).map((r) => ({
      release: r,
      n: by[r],
    }));
</script>

<div
  bind:clientWidth={width}
  class="font-chart relative outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
  role="grid"
  aria-roledescription="heatmap"
  aria-label="Rows of FRED observations by publication month and the quarter they describe. Arrow keys move between squares, with Shift a year at a time."
  tabindex="0"
  {onkeydown}
  onblur={() => (cursor = undefined)}
>
  {#if width > 0}
    <canvas bind:this={canvas} style:width="{width}px" style:height="{height}px" class="block"
    ></canvas>
    <svg
      class="absolute inset-0"
      {width}
      {height}
      aria-hidden="true"
      onpointermove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        cursor = locate(e.clientX - r.left - pad.left, e.clientY - r.top - pad.top);
      }}
      onpointerleave={() => (cursor = undefined)}
    >
      <g transform="translate({pad.left},{pad.top})">
        <line x1="0" x2={plotW} y1={plotH + 0.5} y2={plotH + 0.5} stroke={ink.axis} />
        <line x1="0" x2={plotW} y1="-3.5" y2="-3.5" stroke={ink.axis} />
        <line x1={plotW + 3.5} x2={plotW + 3.5} y1="0" y2={plotH} stroke={ink.axis} />
        {#each yearTicks as t (t)}
          <line x1={x(t * 12)} x2={x(t * 12)} y1={plotH} y2={plotH + 4} stroke={ink.axis} />
          <text x={x(t * 12)} y={plotH + 18} text-anchor="middle" class="tick">{t}</text>
        {/each}
        {#each periodTicks as t (t)}
          <line x1="-4" x2="0" y1={y(t * 4)} y2={y(t * 4)} stroke={ink.axis} />
          <text x="-7" y={y(t * 4)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
        {/each}
        <text x={plotW / 2} y={plotH + 41} text-anchor="middle" class="axis-title"
          >Month published</text
        >
        <text x="8" y="18" class="axis-title">Quarter described</text>
        <!-- Each margin's scale: one round count, at its height and its width. -->
        {#each [round(monthScale.peak)] as t (t)}
          {@const ty = -4 - (TOP * t) / monthScale.peak}
          <line x1="-4" x2="0" y1={ty} y2={ty} stroke={ink.axis} />
          <text x="-7" y={ty} dy="0.32em" text-anchor="end" class="tick">{formatCompact(t)}</text>
        {/each}
        <text x={-pad.left} y={14 - pad.top} class="axis-title">Rows</text>
        {#each [round(peakQuarter)] as t (t)}
          {@const tx = plotW + 4 + (SIDE * t) / peakQuarter}
          <line x1={tx} x2={tx} y1={plotH} y2={plotH + 4} stroke={ink.axis} />
          <text x={tx} y={plotH + 18} text-anchor="middle" class="tick">{formatCompact(t)}</text>
        {/each}
        <text x={plotW + pad.right} y={plotH + 41} text-anchor="end" class="axis-title">Rows</text>
        {#if brokenMonth !== undefined}
          {@const bx = x(brokenMonth + 1) + 4}
          <text
            x={bx > plotW - 40 ? x(brokenMonth) - 4 : bx}
            y={-TOP - 6}
            dy="0.71em"
            text-anchor={bx > plotW - 40 ? "end" : "start"}
            class="tick"
            paint-order="stroke"
            stroke={ink.surface}
            stroke-width="3">{formatCompact(monthScale.broken)}</text
          >
        {/if}
        {#if cursor}
          <!-- Black with a pale edge inside it, to show on every square. -->
          {#each [{ out: 1, stroke: ink.surface }, { out: 2.25, stroke: ink.primary }] as ring (ring.out)}
            <rect
              x={x(cursor.month) - ring.out}
              y={y(cursor.quarter + 1) - ring.out}
              width={x(cursor.month + 1) - x(cursor.month) + 2 * ring.out}
              height={y(cursor.quarter) - y(cursor.quarter + 1) + 2 * ring.out}
              fill="none"
              stroke={ring.stroke}
              stroke-width="1.5"
            />
          {/each}
          <!-- Its month and quarter at the margins, each tick cut clear of the black bars. -->
          {#each [{ at: 4, size: 8, stroke: ink.surface }, { at: 2, size: 3, stroke: ink.primary }] as tick (tick.at)}
            <line
              x1={x(cursor.month)}
              x2={x(cursor.month + 1)}
              y1={-tick.at}
              y2={-tick.at}
              stroke={tick.stroke}
              stroke-width={tick.size}
            />
            <line
              x1={plotW + tick.at}
              x2={plotW + tick.at}
              y1={y(cursor.quarter + 1) - 1}
              y2={y(cursor.quarter) + 1}
              stroke={tick.stroke}
              stroke-width={tick.size}
            />
          {/each}
        {/if}
      </g>
    </svg>
    {#if cursor}
      <Tip
        x={pad.left + x(cursor.month + 1)}
        y={pad.top + (y(cursor.quarter) + y(cursor.quarter + 1)) / 2}
        {width}
        {height}
      >
        <p class="font-semibold">
          {formatQuarter(cursor.quarter)}, as published in {formatMonth(cursor.month)}
        </p>
        <p class="text-secondary">{lag(cursor.month, cursor.quarter)}</p>
        {#if spot && (sum(spot.dated, show) > 0 || sum(spot.walls, show) > 0)}
          <table class="mt-1 w-full tabular-nums">
            <tbody>
              {#each listed(spot.dated) as r (r.release)}
                <tr><td>{r.release} rows</td><td class="text-right">{formatCount(r.n)}</td></tr>
              {/each}
              {#each listed(spot.walls) as r (r.release)}
                <tr class="text-secondary">
                  <td>{r.release}, first vintage</td><td class="text-right">{formatCount(r.n)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        {:else}
          <p class="mt-1 text-secondary">No rows.</p>
        {/if}
      </Tip>
    {/if}
    <div class="mt-1 flex flex-wrap items-center gap-x-5 gap-y-1 pl-9 text-xs text-secondary">
      <span class="inline-flex items-center gap-1.5">
        rows per square
        <svg width="140" height="24" aria-hidden="true">
          <defs>
            <linearGradient id="fred-vintage-map-ramp">
              {#each RAMP as c, i (c)}
                <stop offset={i / (RAMP.length - 1)} stop-color={c} />
              {/each}
            </linearGradient>
          </defs>
          <rect x="4" y="0.5" width="124" height="8" fill="url(#fred-vintage-map-ramp)" />
          {#each legendTicks as t (t)}
            <text
              x={4 + (124 * Math.log(t)) / Math.log(most)}
              y="21"
              text-anchor="middle"
              class="tick">{formatCompact(t)}</text
            >
          {/each}
        </svg>
      </span>
      <span class="inline-flex items-center gap-1.5">
        <span class="inline-block size-2.5 shrink-0 rounded-sm" style:background={WALL}></span>
        first vintage: dated only by when the archive began tracking the series
      </span>
    </div>
  {/if}
</div>
