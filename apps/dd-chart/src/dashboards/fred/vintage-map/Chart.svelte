<script lang="ts">
  // The observations table as one map: publication month across, the quarter each row is about up
  // the side, colour the number of rows (log). First-vintage rows, whose date is only when the
  // archive began tracking a series, are grey underneath. Margins count rows by month (top) and by
  // quarter (right). Hover, tap or arrow keys read one square.
  import chroma from "chroma-js";
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { dark } from "../../../scheme";
  import { formatCompact, formatCount, formatMonth } from "../format";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import {
    FIRST_DESCRIBED,
    FIRST_PUBLISHED,
    formatQuarter,
    tally,
    type Cell,
    type Show,
  } from "./load";

  let { cells, show }: { cells: readonly Cell[]; show: Show } = $props();

  // Few rows pale, many dark blue: from where the ramp clears the background to short of its black end.
  const RAMP = [0.25, 0.5, 0.75, 1, 1.25].map(palette.sequential.continuous);
  // Hex, since a canvas cannot read the CSS variables of `ink`.
  const { figure_background, marker_color } = $derived(dark.current ? palette.dark : palette);
  const wall = $derived(chroma.mix(figure_background, marker_color, 0.25, "rgb").hex());

  let width = $state(0);
  const pad = $derived({ left: 36, right: width < 720 ? 44 : 76, top: 76, bottom: 46 });
  const plotW = $derived(Math.max(0, width - pad.left - pad.right));
  const plotH = $derived(Math.round(Math.min(540, Math.max(360, plotW * 0.48))));
  const height = $derived(pad.top + plotH + pad.bottom);

  // Quarters can run ahead of publication.
  const lastMonth = $derived(cells.reduce((last, c) => Math.max(last, c.month), 0));
  const lastQuarter = $derived(cells.reduce((last, c) => Math.max(last, c.quarter), 0));
  // Both scales are in years.
  const x = $derived(
    scaleLinear()
      .domain([FIRST_PUBLISHED, (lastMonth + 1) / 12])
      .range([0, plotW]),
  );
  const y = $derived(
    scaleLinear()
      .domain([FIRST_DESCRIBED, (lastQuarter + 1) / 4])
      .range([plotH, 0]),
  );
  /** The edges of a square, on whole pixels so neighbours neither overlap nor leave hairline seams. */
  const edges = (month: number, quarter: number) => ({
    left: Math.round(x(month / 12)),
    right: Math.round(x((month + 1) / 12)),
    top: Math.round(y((quarter + 1) / 4)),
    bottom: Math.round(y(quarter / 4)),
  });

  const square = (c: Cell) => c.month * 10_000 + c.quarter;
  // One colour scale for every view, so picking a release only takes squares away.
  const most = $derived(
    [...tally(cells, "all", square).values()].reduce((max, t) => Math.max(max, t.dated), 1),
  );
  const tint = $derived(
    scaleLog<string>()
      .domain(RAMP.map((_, i) => most ** (i / (RAMP.length - 1))))
      .range(RAMP),
  );

  // The margins rescale to the view. A month more than twice the next biggest (the day thousands
  // of Z.1 series entered the archive) would flatten every other bar, so the scale stops at the
  // runner-up and that one bar is drawn broken, its count printed on it.
  const months = $derived(tally(cells, show, (c) => c.month));
  const quarters = $derived(tally(cells, show, (c) => c.quarter));
  const [first, second] = $derived(
    [...months]
      .map(([month, t]) => ({ month, rows: t.dated + t.walls }))
      .toSorted((a, b) => b.rows - a.rows),
  );
  const broken = $derived(first && second && first.rows > 2 * second.rows ? first : undefined);
  const up = $derived(
    scaleLinear()
      .domain([0, (broken ? second : first)?.rows ?? 1])
      .range([0, 42])
      .clamp(true),
  );
  const out = $derived(
    scaleLinear()
      .domain([0, Math.max(...[...quarters.values()].map((t) => t.dated + t.walls))])
      .range([0, pad.right - 18]),
  );

  let canvas = $state.raw<HTMLCanvasElement>();
  $effect(() => {
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    canvas.width = Math.round(width * devicePixelRatio);
    canvas.height = Math.round(height * devicePixelRatio);
    ctx.scale(devicePixelRatio, devicePixelRatio);
    ctx.translate(pad.left, pad.top);
    const fill = (color: string, left: number, top: number, w: number, h: number) => {
      ctx.fillStyle = color;
      ctx.fillRect(left, top, Math.max(1, w), Math.max(1, h));
    };
    for (const [key, t] of tally(cells, show, square)) {
      const e = edges(Math.floor(key / 10_000), key % 10_000);
      fill(t.dated > 0 ? tint(t.dated) : wall, e.left, e.top, e.right - e.left, e.bottom - e.top);
    }
    // Margins: all rows in grey, the dated ones over them; a 1px gap between months.
    for (const [month, t] of months) {
      const { left, right } = edges(month, 0);
      const [all, dated] = [Math.round(up(t.dated + t.walls)), Math.round(up(t.dated))];
      fill(wall, left, -4 - all, right - left - 1, all);
      if (t.dated > 0) fill(marker_color, left, -4 - dated, right - left - 1, dated);
    }
    for (const [quarter, t] of quarters) {
      const { top, bottom } = edges(0, quarter);
      fill(wall, plotW + 4, top, out(t.dated + t.walls), bottom - top);
      if (t.dated > 0) fill(marker_color, plotW + 4, top, out(t.dated), bottom - top);
    }
    // The broken bar: a notch two thirds of the way up.
    if (broken) {
      const { left, right } = edges(broken.month, 0);
      ctx.clearRect(left - 1, -32, right - left + 2, 3);
    }
  });

  let cursor = $state.raw<{ readonly month: number; readonly quarter: number }>();
  const read = $derived(
    cells
      .filter(
        (c) =>
          c.month === cursor?.month &&
          c.quarter === cursor.quarter &&
          (show === "all" || c.release === show),
      )
      .toSorted((a, b) => b.dated - a.dated),
  );

  const STEPS: Partial<Record<string, readonly [number, number]>> = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, 1],
    ArrowDown: [0, -1],
  };
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") cursor = undefined;
    const step = STEPS[e.key];
    if (step === undefined) return;
    e.preventDefault();
    // Shift moves a year at a time.
    const [dm, dq] = e.shiftKey ? [step[0] * 12, step[1] * 4] : step;
    const at = cursor ?? { month: lastMonth, quarter: lastQuarter - 4 };
    cursor = {
      month: Math.max(FIRST_PUBLISHED * 12, Math.min(lastMonth, at.month + dm)),
      quarter: Math.max(FIRST_DESCRIBED * 4, Math.min(lastQuarter, at.quarter + dq)),
    };
  }

  /** Whole years from the start of the quarter to the month it was published, for the tooltip. */
  function lag(month: number, quarter: number): string {
    const years = Math.floor(month / 12 - quarter / 4);
    if (years < 0) return "published before the quarter began";
    if (years < 1) return "published within a year of the quarter's start";
    return `published ${String(years)} ${years === 1 ? "year" : "years"} after the quarter began`;
  }
</script>

<div
  bind:clientWidth={width}
  class="font-chart relative focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
  role="grid"
  aria-roledescription="heatmap"
  aria-label="Rows of FRED observations by publication month and the quarter they describe. Arrow keys move between squares, with Shift a year at a time."
  tabindex="0"
  {onkeydown}
  {...pointing(
    (px, py) => {
      const [left, top] = [px - pad.left, py - pad.top];
      const inside = left >= 0 && left < plotW && top >= 0 && top < plotH;
      cursor = inside
        ? { month: Math.floor(x.invert(left) * 12), quarter: Math.floor(y.invert(top) * 4) }
        : undefined;
    },
    () => (cursor = undefined),
  )}
>
  {#if width > 0}
    <canvas bind:this={canvas} style:width="{width}px" style:height="{height}px" class="block"
    ></canvas>
    <svg class="absolute inset-0" {width} {height} aria-hidden="true">
      <g transform="translate({pad.left},{pad.top})">
        <line x1="0" x2={plotW} y1={plotH + 0.5} y2={plotH + 0.5} stroke={ink.axis} />
        <line x1="0" x2={plotW} y1="-3.5" y2="-3.5" stroke={ink.axis} />
        <line x1={plotW + 3.5} x2={plotW + 3.5} y1="0" y2={plotH} stroke={ink.axis} />
        {#each x.ticks(plotW < 560 ? 4 : 8) as t (t)}
          <line x1={x(t)} x2={x(t)} y1={plotH} y2={plotH + 4} stroke={ink.axis} />
          <text x={x(t)} y={plotH + 18} text-anchor="middle" class="tick">{t}</text>
        {/each}
        {#each y.ticks(8) as t (t)}
          <line x1="-4" x2="0" y1={y(t)} y2={y(t)} stroke={ink.axis} />
          <text x="-7" y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
        {/each}
        <text x={plotW / 2} y={plotH + 41} text-anchor="middle" class="axis-title"
          >Month published</text
        >
        <text x="8" y="18" class="axis-title">Quarter described</text>
        <!-- Each margin's scale: one round count, at its height and its width. -->
        {#each up.ticks(2).slice(-1) as t (t)}
          {@const ty = -4 - up(t)}
          <line x1="-4" x2="0" y1={ty} y2={ty} stroke={ink.axis} />
          <text x="-7" y={ty} dy="0.32em" text-anchor="end" class="tick">{formatCompact(t)}</text>
        {/each}
        <text x={-pad.left} y={14 - pad.top} class="axis-title">Rows</text>
        {#each out.ticks(2).slice(-1) as t (t)}
          {@const tx = plotW + 4 + out(t)}
          <line x1={tx} x2={tx} y1={plotH} y2={plotH + 4} stroke={ink.axis} />
          <text x={tx} y={plotH + 18} text-anchor="middle" class="tick">{formatCompact(t)}</text>
        {/each}
        <text x={plotW + pad.right} y={plotH + 41} text-anchor="end" class="axis-title">Rows</text>
        {#if broken}
          {@const { left, right } = edges(broken.month, 0)}
          {@const flip = right > plotW - 44}
          <text
            x={flip ? left - 4 : right + 4}
            y="-48"
            dy="0.71em"
            text-anchor={flip ? "end" : "start"}
            class="tick"
            paint-order="stroke"
            stroke={ink.surface}
            stroke-width="3">{formatCompact(broken.rows)}</text
          >
        {/if}
        {#if cursor}
          {@const { left, right, top, bottom } = edges(cursor.month, cursor.quarter)}
          <!-- Black with a pale edge inside it, to show on every square. -->
          {#each [{ out: 1, stroke: ink.surface }, { out: 2.25, stroke: ink.primary }] as ring (ring.out)}
            <rect
              x={left - ring.out}
              y={top - ring.out}
              width={right - left + 2 * ring.out}
              height={bottom - top + 2 * ring.out}
              fill="none"
              stroke={ring.stroke}
              stroke-width="1.5"
            />
          {/each}
          <!-- Its month and quarter at the margins, each tick cut clear of the black bars. -->
          {#each [{ at: 4, size: 8, stroke: ink.surface }, { at: 2, size: 3, stroke: ink.primary }] as tick (tick.at)}
            <path
              d="M{left},{-tick.at}H{right}M{plotW + tick.at},{top - 1}V{bottom + 1}"
              stroke={tick.stroke}
              stroke-width={tick.size}
            />
          {/each}
        {/if}
      </g>
    </svg>
    {#if cursor}
      {@const { right, top, bottom } = edges(cursor.month, cursor.quarter)}
      <Tip x={pad.left + right} y={pad.top + (top + bottom) / 2} {width} {height}>
        <p class="font-semibold">
          {formatQuarter(cursor.quarter)}, as published in {formatMonth(cursor.month)}
        </p>
        <p class="text-secondary">{lag(cursor.month, cursor.quarter)}</p>
        <table class="mt-1 w-full tabular-nums">
          <tbody>
            {#each read.filter((c) => c.dated > 0) as c (c.release)}
              <tr><td>{c.release} rows</td><td class="text-right">{formatCount(c.dated)}</td></tr>
            {/each}
            {#each read.filter((c) => c.walls > 0) as c (c.release)}
              <tr class="text-secondary">
                <td>{c.release}, first vintage</td>
                <td class="text-right">{formatCount(c.walls)}</td>
              </tr>
            {/each}
            {#if read.length === 0}<tr><td class="text-secondary">No rows.</td></tr>{/if}
          </tbody>
        </table>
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
          {#each [1, 10, 100, 1000, 10_000].filter((t) => t <= most) as t (t)}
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
        <span class="inline-block size-2.5 shrink-0 rounded-sm" style:background={wall}></span>
        first vintage: dated only by when the archive began tracking the series
      </span>
    </div>
  {/if}
</div>
