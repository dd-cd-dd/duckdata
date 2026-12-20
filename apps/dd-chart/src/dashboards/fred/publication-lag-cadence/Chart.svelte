<script lang="ts">
  import { scaleLog, scaleSqrt, scaleSymlog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCount, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import {
    CADENCE_WORDS,
    FREQUENCIES,
    formatGap,
    formatLag,
    formatPerPeriod,
    type Group,
    type Timing,
  } from "./load";

  let { timing }: { timing: Timing } = $props();

  let width = $state(0);
  const narrow = $derived(width < 640);
  const height = $derived(narrow ? 380 : 460);
  const M = { top: 22, right: 18, bottom: 40, left: 52 } as const;

  const lags = $derived(timing.groups.map((g) => g.lag));
  const rates = $derived(timing.groups.map((g) => g.perPeriod));
  const x = $derived(
    scaleSymlog()
      .constant(1)
      .domain([Math.min(-2, ...lags) * 1.2, Math.max(...lags) * 1.3])
      .range([M.left, Math.max(M.left + 1, width - M.right)]),
  );
  const y = $derived(
    scaleLog()
      .domain([Math.min(0.5, ...rates) / 1.6, Math.max(2, ...rates) * 1.6])
      .range([height - M.bottom, M.top]),
  );
  const r = $derived(
    scaleSqrt()
      .domain([0, Math.max(...timing.groups.map((g) => g.series))])
      .range([0, narrow ? 22 : 30]),
  );
  const radius = (g: Group): number => Math.max(3.5, r(g.series));

  const X_TICKS: readonly (readonly [number, string, boolean])[] = [
    [-91, "−3 mo", true],
    [-30, "−1 mo", true],
    [-7, "−1 wk", false],
    [-1, "−1 d", false],
    [0, "0", true],
    [1, "1 d", true],
    [7, "1 wk", true],
    [30, "1 mo", true],
    [91, "3 mo", true],
    [365, "1 yr", true],
    [730, "2 yr", false],
  ];
  const Y_TICKS: readonly (readonly [number, string])[] = [
    [1 / 90, "1 in 90"],
    [1 / 30, "1 in 30"],
    [1 / 7, "1 in 7"],
    [1 / 2, "1 in 2"],
    [1, "once"],
    [2, "2×"],
    [4, "4×"],
    [8, "8×"],
  ];
  const xTicks = $derived(
    X_TICKS.filter(([v, , wide]) => {
      const [a, b] = x.domain();
      return v >= (a ?? 0) && v <= (b ?? 0) && (wide || !narrow);
    }),
  );
  const yTicks = $derived(
    Y_TICKS.filter(([v]) => {
      const [a, b] = y.domain();
      return v >= (a ?? 0) && v <= (b ?? 0);
    }),
  );

  interface Dot {
    readonly g: Group;
    readonly cx: number;
    readonly cy: number;
    readonly r: number;
  }
  // Largest first, so a small bubble is never hidden under a big one.
  const dots = $derived(
    timing.groups
      .map((g): Dot => ({ g, cx: x(g.lag), cy: y(g.perPeriod), r: radius(g) }))
      .toSorted((a, b) => b.r - a.r),
  );
  // Keyboard order: left to right, then top to bottom.
  const order = $derived(dots.toSorted((a, b) => a.cx - b.cx || a.cy - b.cy));

  interface Label {
    readonly key: string;
    /** One or two lines. */
    readonly lines: readonly string[];
    readonly x: number;
    /** The first line's middle. */
    readonly y: number;
    readonly anchor: "start" | "end" | "middle";
  }
  const LINE = 13;
  /**
   * Direct labels, placed greedily in order of interest: right of the bubble, else left, above,
   * below, then above or below running off to either side; a label that would cross another label,
   * any bubble or the plot's edge is dropped (the tooltip still names it). A group off the
   * once-a-period line says how often it is published on a second line; a small one is left
   * unlabelled where its release already has a label.
   */
  const labels = $derived.by((): Label[] => {
    if (width === 0) return [];
    const maxLag = Math.max(...lags);
    const off = (g: Group): boolean => g.perPeriod >= 1.5 || g.perPeriod <= 0.67;
    // Big and off the line, then published early, the latest, big, and small and off the line.
    const rank = (g: Group): number =>
      off(g) && g.series >= 40
        ? 0
        : g.lag < 0
          ? 1
          : g.lag === maxLag
            ? 2
            : g.series >= 40
              ? 3
              : off(g)
                ? 4
                : 5;
    const placed: { x0: number; x1: number; y0: number; y1: number }[] = [];
    const out: Label[] = [];
    const named: string[] = [];
    for (const d of dots
      .filter((d) => rank(d.g) < 5)
      .toSorted((a, b) => rank(a.g) - rank(b.g) || b.g.series - a.g.series)) {
      const { g } = d;
      // A small group is not labelled where its release already is: the tooltip tells them apart.
      if (rank(g) === 4 && named.includes(g.release)) continue;
      const lines = off(g)
        ? [g.short, `${g.frequency.label.toLowerCase()}, published ${CADENCE_WORDS[g.cadence]}`]
        : [g.short];
      const w = Math.max(...lines.map((l) => textWidth(l)));
      const h = LINE * lines.length;
      // Each candidate as the box's left edge and top, and where its text starts.
      const up = d.cy - d.r - 3 - h;
      const down = d.cy + d.r + 3;
      const mid = d.cy - h / 2;
      const options: { x0: number; y0: number; anchor: Label["anchor"] }[] = [
        { x0: d.cx + d.r + 4, y0: mid, anchor: "start" },
        { x0: d.cx - d.r - 4 - w, y0: mid, anchor: "end" },
        { x0: d.cx - d.r - 12 - w, y0: mid, anchor: "end" },
        // Above and below: centred, then running off to either side, then a line further out.
        ...[up, down, up - LINE, down + LINE].flatMap((y0) =>
          (["middle", "start", "end"] satisfies Label["anchor"][]).map((anchor) => ({
            x0: anchor === "middle" ? d.cx - w / 2 : anchor === "start" ? d.cx - 4 : d.cx + 4 - w,
            y0,
            anchor,
          })),
        ),
      ];
      const fit = options.find((o) => {
        const box = { x0: o.x0, x1: o.x0 + w, y0: o.y0, y1: o.y0 + h };
        if (
          box.x0 < M.left ||
          box.x1 > width - M.right ||
          box.y0 < M.top ||
          box.y1 > height - M.bottom
        )
          return false;
        if (placed.some((p) => p.x0 < box.x1 && box.x0 < p.x1 && p.y0 < box.y1 && box.y0 < p.y1))
          return false;
        // A bubble is in the way when the nearest point of the box is inside it.
        return !dots.some(
          (o2) =>
            o2 !== d &&
            Math.hypot(
              o2.cx - Math.min(Math.max(o2.cx, box.x0), box.x1),
              o2.cy - Math.min(Math.max(o2.cy, box.y0), box.y1),
            ) < o2.r,
        );
      });
      if (fit === undefined) continue;
      named.push(g.release);
      placed.push({ x0: fit.x0, x1: fit.x0 + w, y0: fit.y0, y1: fit.y0 + h });
      out.push({
        key: g.key,
        lines,
        x: fit.anchor === "start" ? fit.x0 : fit.anchor === "end" ? fit.x0 + w : fit.x0 + w / 2,
        y: fit.y0 + LINE / 2,
        anchor: fit.anchor,
      });
    }
    return out;
  });

  // What the pointer or keyboard is on: one bubble, and every bubble drawn on the same spot.
  let at = $state<Dot>();
  const stack = $derived(
    at === undefined
      ? []
      : dots
          .filter((d) => at !== undefined && Math.hypot(d.cx - at.cx, d.cy - at.cy) <= 4)
          .toSorted((a, b) => b.g.series - a.g.series),
  );
  const onKeys = $derived(new Set(stack.map((d) => d.g.key)));

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const px = e.clientX - box.left;
    const py = e.clientY - box.top;
    // The smallest bubble under the pointer, else the nearest edge within 6px.
    let best: Dot | undefined;
    let bestScore = Infinity;
    for (const d of dots) {
      const edge = Math.hypot(d.cx - px, d.cy - py) - d.r;
      const score = edge <= 0 ? d.r - 1000 : edge;
      if (edge <= 6 && score < bestScore) {
        best = d;
        bestScore = score;
      }
    }
    at = best;
  }

  function key(e: KeyboardEvent) {
    const n = order.length;
    if (["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) {
      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
      const i = at === undefined ? -1 : order.findIndex((d) => d.g.key === at?.g.key);
      at = order[i === -1 ? (step > 0 ? 0 : n - 1) : (i + step + n) % n];
    } else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const valueText = $derived(
    at === undefined
      ? "Bubbles; arrow keys step through them"
      : `${at.g.release}, ${at.g.frequency.label.toLowerCase()} series published ${CADENCE_WORDS[at.g.cadence]}: ${formatCount(at.g.series)} series, first figures ${formatLag(at.g.lag)}, then ${formatGap(at.g.gap)}`,
  );
</script>

<ul
  class="font-chart mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
  aria-label="Frequencies"
>
  <li class="text-secondary">Stated frequency</li>
  {#each FREQUENCIES as f (f.id)}
    <li class="inline-flex items-center gap-1.5">
      <span
        class="inline-block size-2.5 rounded-full border border-ink"
        style:background-color={f.color}
      ></span>
      {f.label}
    </li>
  {/each}
  <li class="text-secondary">· bubble area: number of series</li>
</ul>

<div
  class="font-chart relative outline-none focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Series grouped by release, frequency and cadence: days from period end to first figure against publications per period"
  aria-valuemin={0}
  aria-valuemax={order.length - 1}
  aria-valuenow={at === undefined ? 0 : order.findIndex((d) => d.g.key === at?.g.key)}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (at = undefined)}
  onpointermove={point}
  onpointerleave={() => (at = undefined)}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each yTicks as [v, label] (v)}
        <text
          x={M.left - 6}
          y={y(v)}
          dy="0.32em"
          text-anchor="end"
          class="text-[11px] tabular-nums"
          fill={v === 1 ? ink.primary : ink.secondary}>{label}</text
        >
      {/each}
      {#each xTicks as [v, label] (v)}
        <text
          x={x(v)}
          y={height - M.bottom + 14}
          text-anchor="middle"
          class="text-[11px] tabular-nums"
          fill={v === 0 ? ink.primary : ink.secondary}>{label}</text
        >
      {/each}
      <text x={x(0) - 6} y={M.top - 8} text-anchor="end" class="text-[11px]" fill={ink.secondary}
        >before the period ends</text
      >
      <text x={x(0) + 6} y={M.top - 8} class="text-[11px]" fill={ink.secondary}>after</text>
      <text
        x={width - M.right}
        y={height - 6}
        text-anchor="end"
        class="text-[11px]"
        fill={ink.secondary}>a period's first figure, from the period's last day →</text
      >
      <g class="on-black">
        <rect
          x={M.left}
          y={M.top}
          width={Math.max(0, width - M.right - M.left)}
          height={height - M.top - M.bottom}
          fill={ink.surface}
        />
        <!-- Before the period ends: lighter. -->
        <rect
          x={M.left}
          y={M.top}
          width={Math.max(0, x(0) - M.left)}
          height={height - M.top - M.bottom}
          fill={ink.track}
        />
        {#each yTicks as [v] (v)}
          <line
            x1={M.left}
            x2={width - M.right}
            y1={y(v)}
            y2={y(v)}
            stroke={v === 1 ? ink.axis : ink.hairline}
            stroke-width={v === 1 ? 1.5 : 1}
          />
        {/each}
        <line
          x1={x(0)}
          x2={x(0)}
          y1={M.top}
          y2={height - M.bottom}
          stroke={ink.axis}
          stroke-width="1.5"
        />
        <text x={M.left + 6} y={M.top + 14} class="text-[11px]" fill={ink.secondary}
          >↑ publications per period</text
        >

        {#each dots as d (d.g.key)}
          <circle
            cx={d.cx}
            cy={d.cy}
            r={d.r}
            fill={d.g.frequency.color}
            fill-opacity={at === undefined || onKeys.has(d.g.key) ? 1 : 0.3}
            stroke={ink.surface}
          />
        {/each}
        {#each labels as l (l.key)}
          <text
            x={l.x}
            y={l.y}
            dy="0.32em"
            text-anchor={l.anchor}
            class="pointer-events-none stroke-page stroke-[3px] text-[11px] [paint-order:stroke]"
            fill={ink.primary}
            opacity={at === undefined || onKeys.has(l.key) ? 1 : 0.35}
            >{#each l.lines as line, i (i)}<tspan
                x={l.x}
                dy={i === 0 ? 0 : LINE}
                fill={i === 0 ? ink.primary : ink.secondary}>{line}</tspan
              >{/each}</text
          >
        {/each}
        {#if at !== undefined}
          <circle
            cx={at.cx}
            cy={at.cy}
            r={at.r + 2}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
        {/if}
      </g>
    </svg>

    {#if at !== undefined}
      <Tip x={at.cx} y={at.cy} gap={at.r + 8} {width} {height}>
        <div class="space-y-2">
          {#each stack as { g } (g.key)}
            <div>
              <p class="flex items-start gap-1.5 font-semibold whitespace-normal">
                <span
                  class="mt-1 inline-block size-2.5 shrink-0 rounded-full border border-ink"
                  style:background-color={g.frequency.color}
                ></span>
                {g.release}
              </p>
              <p class="text-secondary">
                {formatCount(g.series)}
                {g.frequency.label.toLowerCase()}
                series, published {CADENCE_WORDS[g.cadence]}
              </p>
              <p class="mt-1">
                First figure {formatLag(g.lag)}; then published {formatGap(g.gap)}, {formatPerPeriod(
                  g.perPeriod,
                  g.frequency.period,
                )}.
              </p>
              <p class="mt-1 text-secondary">
                e.g. <span class="font-mono text-ink">{g.example.id}</span>
                {g.example.title}
              </p>
            </div>
          {/each}
        </div>
      </Tip>
    {/if}
  {/if}
</div>
