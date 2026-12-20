<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatChange, formatCompact, formatMonth, formatYears } from "../format";
  import Tip from "../Tip.svelte";
  import { EMPLOYERS, HALF, NAMES, PANELS, type Employer, type Jobs } from "./load";

  // One panel per employer on one time axis. Each panel has its own level but all share one log
  // scale per pixel, so the same height is the same percentage change in every panel.
  let { jobs }: { jobs: Jobs } = $props();

  const LINE = palette.categorical[0];
  /** Total height of the four panels' plots; each takes its share by its log range. */
  const PLOT = 520;
  const [left, right, head, gap, bottom] = [44, 52, 22, 12, 24];
  let width = $state(0);
  const n = $derived(jobs.length);
  const month = (i: number) => formatMonth(jobs.first + i);
  const x = $derived(
    scaleLinear()
      .domain([0, n - 1])
      .range([left, Math.max(left + 1, width - right)]),
  );
  const ranges = $derived(
    PANELS.map((employer) => {
      const v = jobs.series[employer].jobs;
      return { employer, lo: Math.min(...v) / 1.015, hi: Math.max(...v) * 1.015 };
    }),
  );
  /** Pixels per unit of natural log: the one proportional scale every panel shares. */
  const perLog = $derived(PLOT / ranges.reduce((s, r) => s + Math.log(r.hi / r.lo), 0));
  const panels = $derived.by(() => {
    let top = 0;
    return ranges.map(({ employer, lo, hi }) => {
      const h = perLog * Math.log(hi / lo);
      const y0 = top + head;
      top = y0 + h + gap;
      const count = Math.max(3, Math.round(h / 32));
      const marks = scaleLinear().domain([lo, hi]).ticks(count);
      const step = (marks[1] ?? hi) - (marks[0] ?? lo);
      return {
        employer,
        y0,
        h,
        y: scaleLog()
          .domain([lo, hi])
          .range([y0 + h, y0]),
        ticks: marks,
        digits: step >= 1e6 ? 0 : step >= 1e5 ? 1 : 2,
      };
    });
  });
  const height = $derived((panels.at(-1)?.y0 ?? 0) + (panels.at(-1)?.h ?? 0) + bottom);
  const plotTop = $derived(panels[0]?.y0 ?? 0);
  const plotBottom = $derived(height - bottom);
  const years = $derived(
    Array.from({ length: n }, (_, i) => jobs.first + i).flatMap((m, i) =>
      m % 12 === 0 && (m / 12) % (width >= 560 ? 5 : 10) === 0 ? [{ i, year: m / 12 }] : [],
    ),
  );
  const path = (v: readonly number[], y: (v: number) => number, from = 0) =>
    v.map((s, k) => `${k === 0 ? "M" : "L"}${x(k + from).toFixed(1)},${y(s).toFixed(1)}`).join("");

  /** The month index under the pointer or the keyboard. */
  let at = $state<number | undefined>(undefined);
  function point(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const i = Math.round(x.invert(e.clientX - e.currentTarget.getBoundingClientRect().left));
    at = Math.max(0, Math.min(n - 1, i));
  }
  function key(e: KeyboardEvent) {
    const from = at ?? n - 1;
    const steps: Readonly<Record<string, number>> = {
      ArrowLeft: from - 1,
      ArrowRight: from + 1,
      PageUp: from - 12,
      PageDown: from + 12,
      Home: 0,
      End: n - 1,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    at = Math.max(0, Math.min(n - 1, to));
  }
  const value = (employer: Employer, i: number) => jobs.series[employer].jobs[i] ?? 0;
  const readout = (i: number) =>
    EMPLOYERS.map((e) => `${NAMES[e]} ${formatCompact(value(e, i))}`).join(", ");
</script>

{#snippet dot(i: number, cy: number)}
  <circle cx={x(i)} {cy} r={4} fill={LINE} stroke={ink.primary} />
{/snippet}

<div bind:clientWidth={width} class="font-chart relative">
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      aria-label="Month: jobs at private employers and at local, state and federal government"
      aria-valuemin={0}
      aria-valuemax={n - 1}
      aria-valuenow={at ?? n - 1}
      aria-valuetext="{month(at ?? n - 1)}: {readout(at ?? n - 1)}"
      class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      tabindex="0"
      onpointermove={point}
      onpointerleave={() => (at = undefined)}
      onkeydown={key}
      onfocus={() => (at ??= n - 1)}
      onblur={() => (at = undefined)}
    >
      {#each jobs.downturns as s (s.from)}
        <rect
          x={x(s.from - 0.5)}
          width={x(s.to + 0.5) - x(s.from - 0.5)}
          y={plotTop}
          height={plotBottom - plotTop}
          fill={ink.wash}
        />
      {/each}
      <g font-size={11} fill={ink.secondary} class="tabular-nums">
        {#each years as t (t.i)}
          <line x1={x(t.i)} x2={x(t.i)} y1={plotBottom} y2={plotBottom + 4} stroke={ink.axis} />
          <text x={x(t.i)} y={height - 6} text-anchor="middle">{t.year}</text>
        {/each}
      </g>
      {#each panels as p (p.employer)}
        {@const s = jobs.series[p.employer]}
        {@const last = s.jobs[n - 1] ?? 0}
        <text x={left} y={p.y0 - 8} font-size={12} font-weight={600} fill={ink.primary}
          >{NAMES[p.employer]}</text
        >
        <g font-size={11} fill={ink.secondary} class="tabular-nums">
          {#each p.ticks as t (t)}
            <text x={left - 6} y={p.y(t) + 4} text-anchor="end">{(t / 1e6).toFixed(p.digits)}M</text
            >
          {/each}
        </g>
        <!-- The blue is too pale for a thin line on the page, so it is edged in black, but not where
          the months are so close that the edges would fill the gaps between them. -->
        {#each [{ stroke: ink.primary, w: x(1) - x(0) >= 1.5 ? 2.3 : 0 }, { stroke: LINE, w: 1.5 }] as line (line.w)}
          <path d={path(s.jobs, p.y)} fill="none" stroke={line.stroke} stroke-width={line.w} />
        {/each}
        <path
          d={path(s.trend, p.y, HALF)}
          fill="none"
          stroke={ink.mixed}
          stroke-width={2}
          stroke-linejoin="round"
        />
        <text
          x={x(n - 1) + 6}
          y={p.y(last) + 4}
          font-size={11}
          fill={ink.primary}
          class="tabular-nums">{formatCompact(last)}</text
        >
        <g
          font-size={11}
          fill={ink.primary}
          stroke={ink.surface}
          stroke-width={3}
          paint-order="stroke"
        >
          {#if p.employer === "private"}
            {#each jobs.downturns as d (d.from)}
              <text
                x={x((d.from + d.to) / 2)}
                y={p.y0 + 12}
                fill={ink.secondary}
                text-anchor="middle"
                >{formatYears(
                  Math.floor((jobs.first + d.from) / 12),
                  Math.floor((jobs.first + d.to) / 12),
                )}</text
              >
            {/each}
            {@const c = jobs.cliff}
            {@const [v0, v1] = [value("private", c.from), value("private", c.to)]}
            {@render dot(c.to, p.y(v1))}
            <text x={x(c.to) - 8} y={p.y(v1) + 4} text-anchor="end"
              >{month(c.from).slice(0, 3)}–{month(c.to)}: {formatCompact(v1 - v0)} ({formatChange(
                v1 / v0 - 1,
              )})</text
            >
          {:else if p.employer === "local"}
            <!-- The shared proportional scale's key: this height is a 10% change in every panel. -->
            {@const [bx, by] = [x(n - 1) + 10, p.y0 + p.h]}
            <path
              d="M{bx - 3},{by}h6M{bx},{by}v{-perLog * Math.log(1.1)}M{bx - 3},{by -
                perLog * Math.log(1.1)}h6"
              stroke={ink.secondary}
              stroke-width={1}
              fill="none"
            />
            <text x={bx + 7} y={by - (perLog * Math.log(1.1)) / 2 + 4} fill={ink.secondary}
              >10%</text
            >
            {@const summer = jobs.summers.at(-1)}
            {#if summer !== undefined}
              {@render dot(summer.jul, p.y(value("local", summer.jul)))}
              <text x={x(summer.jul) - 8} y={p.y(value("local", summer.jul)) + 4} text-anchor="end"
                >May–{month(summer.jul)}: {formatChange(summer.change)}</text
              >
            {/if}
          {:else if p.employer === "federal"}
            {#each jobs.census as peak (peak)}
              {@render dot(peak, p.y(value("federal", peak)))}
              <text x={x(peak) + 8} y={p.y(value("federal", peak)) + 4}>census</text>
            {/each}
          {/if}
        </g>
      {/each}

      {#if at !== undefined}
        {@const cx = x(at)}
        <line
          x1={cx}
          x2={cx}
          y1={plotTop}
          y2={plotBottom}
          stroke={ink.primary}
          stroke-opacity={0.35}
        />
        {#each panels as p (p.employer)}
          <circle {cx} cy={p.y(value(p.employer, at))} r={4} fill={LINE} stroke={ink.primary} />
        {/each}
      {/if}
    </svg>
  {/if}

  {#if at !== undefined}
    {@const cx = x(at)}
    <Tip
      title={month(at)}
      sub={at >= jobs.preliminary ? "Preliminary" : undefined}
      left={cx > width / 2 ? cx - 300 : cx + 12}
      top={0}
      width="w-72"
    >
      <div class="mt-1 grid grid-cols-[auto_1fr_auto] gap-x-2 tabular-nums">
        <span></span><span></span><span class="text-right text-secondary">on a year</span>
        {#each EMPLOYERS as e (e)}
          {@const v = value(e, at)}
          <span class={["text-right font-semibold", e === "all" && "mt-1"]}>{formatCompact(v)}</span
          >
          <span class={["text-secondary", e === "all" && "mt-1"]}>{NAMES[e]}</span>
          <span class={["text-right text-secondary", e === "all" && "mt-1"]}
            >{at >= 12 ? formatChange(v / value(e, at - 12) - 1) : ""}</span
          >
        {/each}
      </div>
    </Tip>
  {/if}
</div>
