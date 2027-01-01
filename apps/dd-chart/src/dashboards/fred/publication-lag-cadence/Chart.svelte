<script lang="ts">
  import { scaleLog, scaleSqrt, scaleSymlog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import Field from "../Field.svelte";
  import { formatCount, formatMonth, shortRelease, textWidth } from "../format";
  import { SWATCH } from "../neutral";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import { FREQUENCIES, type Group } from "./load";

  let { groups }: { groups: readonly Group[] } = $props();

  let width = $state(0);
  const narrow = $derived(width < 640);
  const height = $derived(narrow ? 380 : 460);
  const M = { top: 30, right: 18, bottom: 46, left: 56 } as const;

  const lags = $derived(groups.map((g) => g.lag));
  const rates = $derived(groups.map((g) => g.perPeriod));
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
      .domain([0, Math.max(...groups.map((g) => g.series))])
      .range([0, narrow ? 22 : 30]),
  );

  const xTicks = $derived(
    [-100, -10, -1, 0, 1, 10, 100, 1000].filter((v) => x(v) >= M.left && x(v) <= width - M.right),
  );
  const yTicks = $derived(
    (
      [
        [0.01, "1 in 100"],
        [0.1, "1 in 10"],
        [1, "1"],
        [10, "10"],
      ] as const
    ).filter(([v]) => y(v) >= M.top && y(v) <= height - M.bottom),
  );

  // Largest first, so a small bubble is never hidden under a big one.
  const dots = $derived(
    groups
      .map((g) => ({ g, cx: x(g.lag), cy: y(g.perPeriod), r: Math.max(3.5, r(g.series)) }))
      .toSorted((a, b) => b.r - a.r),
  );
  // Keyboard order: left to right, then top to bottom.
  const order = $derived(dots.toSorted((a, b) => a.cx - b.cx || a.cy - b.cy));

  /**
   * The releases with most series, and the ones at the ends of the axes: the latest, the earliest
   * and the least often published. Each is named once, at its largest bubble, where the name first
   * clears the plot's edge, the gridlines, the bubbles and the other names; else only the tooltip
   * names it.
   */
  const labels = $derived.by(() => {
    const LINE = TEXT.markLabel + 2;
    const ends = [Math.max(...lags), Math.min(...lags)];
    const rarest = Math.min(...rates);
    const taken = [
      ...yTicks.map(([v]) => ({ x0: 0, x1: width, y0: y(v), y1: y(v) })),
      ...dots.map((d) => ({ x0: d.cx - d.r, x1: d.cx + d.r, y0: d.cy - d.r, y1: d.cy + d.r })),
    ];
    const out: { g: Group; text: string; x: number; y: number }[] = [];
    for (const { g, cx, cy, r } of dots) {
      if (g.series < 60 && !ends.includes(g.lag) && g.perPeriod !== rarest) continue;
      if (out.some((l) => l.g.release === g.release)) continue;
      const text = shortRelease(g.release);
      const w = textWidth(text);
      const [right, left] = [cx + r + 4, cx - r - 4 - w];
      const [level, up, down] = [cy - LINE / 2, cy - r - 3 - LINE, cy + r + 3];
      const box = [
        [right, level],
        [left, level],
        ...[up, down].flatMap((y0) => [cx - w / 2, cx - 4, cx + 4 - w].map((x0) => [x0, y0])),
      ]
        .map(([x0 = 0, y0 = 0]) => ({ x0, x1: x0 + w, y0, y1: y0 + LINE }))
        .find(
          (b) =>
            b.x0 >= M.left &&
            b.x1 <= width - M.right &&
            b.y0 >= M.top &&
            b.y1 <= height - M.bottom &&
            !taken.some((t) => t.x0 < b.x1 && b.x0 < t.x1 && t.y0 < b.y1 && b.y0 < t.y1),
        );
      if (box === undefined) continue;
      taken.push(box);
      out.push({ g, text, x: box.x0, y: box.y0 + LINE / 2 });
    }
    return out;
  });

  // What the pointer or keyboard is on: one bubble, and every bubble drawn on the same spot.
  let on = $state.raw<Group>();
  const at = $derived(dots.find((d) => d.g === on));
  const stack = $derived(
    at === undefined ? [] : dots.filter((d) => Math.hypot(d.cx - at.cx, d.cy - at.cy) <= 4),
  );
  const lit = $derived(new Set(stack.map((d) => d.g)));

  // The smallest bubble under the pointer, else the smallest within 6px.
  function point(px: number, py: number) {
    const within = (reach: number) =>
      dots.findLast((d) => Math.hypot(d.cx - px, d.cy - py) <= d.r + reach);
    on = (within(0) ?? within(6))?.g;
  }

  function key(e: KeyboardEvent) {
    if (["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) {
      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
      const i = at === undefined ? Math.min(-step, 0) : order.indexOf(at);
      on = order.at((i + step) % order.length)?.g;
    } else if (e.key === "Escape") on = undefined;
    else return;
    e.preventDefault();
  }

  const count = (g: Group): string =>
    `${formatCount(g.series)} ${g.frequency.label.toLowerCase()} series, last published ${formatMonth(g.last)}`;

  /** "First figure 56 days before the period ends, then every 91 days (once a quarter)". */
  function timing({ lag, gap, perPeriod, frequency: { period } }: Group): string {
    const days = (n: number) => (n === 1 ? "1 day" : `${formatCount(n)} days`);
    const off = Math.round(Math.abs(lag));
    const first =
      off === 0
        ? "the day the period ends"
        : `${days(off)} ${lag < 0 ? "before" : "after"} the period ends`;
    const every = Math.round(gap) <= 1 ? "every day" : `every ${days(Math.round(gap))}`;
    const rate =
      perPeriod >= 1.25
        ? `${perPeriod.toFixed(1)} times a ${period}`
        : perPeriod >= 0.8
          ? `once a ${period}`
          : `once every ${(1 / perPeriod).toFixed(1)} ${period}s`;
    return `First figure ${first}, then ${every}${period === "day" ? "" : ` (${rate})`}`;
  }
</script>

<ul
  class="font-chart mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
  aria-label="Frequencies"
>
  <li class="text-secondary">Stated frequency</li>
  {#each FREQUENCIES as f (f.id)}
    <li class="inline-flex items-center gap-1.5">
      <span class="{SWATCH} size-2.5 rounded-full" style:background-color={f.color}></span>
      {f.label}
    </li>
  {/each}
  <li class="text-secondary">· bubble area: number of series</li>
</ul>

<div
  class="font-chart relative focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Series grouped by release, frequency and cadence: days from period end to first figure against publications per period"
  aria-valuemin={0}
  aria-valuemax={order.length - 1}
  aria-valuenow={at === undefined ? 0 : order.indexOf(at)}
  aria-valuetext={at === undefined
    ? "Bubbles; arrow keys step through them"
    : `${at.g.release}: ${count(at.g)}. ${timing(at.g)}`}
  onkeydown={key}
  {...pointing(point, () => (on = undefined))}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each yTicks as [v, label] (v)}
        <text x={M.left - 10} y={y(v)} dy="0.32em" text-anchor="end" class="tick">{label}</text>
      {/each}
      {#each xTicks as v (v)}
        <text x={x(v)} y={height - M.bottom + 18} text-anchor="middle" class="tick"
          >{String(v).replace("-", "−")}</text
        >
      {/each}
      <text x={0} y={14} class="axis-title">Publications per period</text>
      <text
        x={(M.left + width - M.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Days from period end to first figure</text
      >
      <Field
        x={M.left}
        y={M.top}
        width={width - M.left - M.right}
        height={height - M.top - M.bottom}
      >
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
        {#each dots as d (d.g)}
          <circle
            cx={d.cx}
            cy={d.cy}
            r={d.r}
            fill={d.g.frequency.color}
            fill-opacity={at === undefined || lit.has(d.g) ? 1 : 0.3}
            stroke={ink.surface}
            stroke-width="0.75"
            stroke-opacity={at === undefined || lit.has(d.g) ? 1 : 0.3}
          />
        {/each}
        {#each labels as l (l.g)}
          <text
            x={l.x}
            y={l.y}
            dy="0.32em"
            class="mark-label pointer-events-none stroke-surface stroke-[3px] [paint-order:stroke]"
            fill={ink.primary}
            opacity={at === undefined || lit.has(l.g) ? 1 : 0.35}>{l.text}</text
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
      </Field>
    </svg>

    {#if at !== undefined}
      <Tip x={at.cx} y={at.cy} gap={at.r + 8} {width} {height}>
        <div class="space-y-2">
          <!-- Bubbles on one spot often share their timing: it heads those it holds for. -->
          {#each stack as { g }, i (g)}
            {@const before = stack[i - 1]}
            {#if before === undefined || timing(before.g) !== timing(g)}
              <p>{timing(g)}</p>
            {/if}
            <div>
              <p class="flex items-start gap-1.5 font-semibold">
                <span
                  class="mt-1 inline-block size-2.5 shrink-0 rounded-full"
                  style:background-color={g.frequency.color}
                ></span>
                {g.release}
              </p>
              <p class="text-secondary">{count(g)}</p>
              {#if stack.length === 1}
                <p class="mt-1 text-secondary">
                  e.g. <span class="font-mono text-ink">{g.exampleId}</span>
                  {g.exampleTitle}
                </p>
              {/if}
            </div>
          {/each}
        </div>
      </Tip>
    {/if}
  {/if}
</div>
