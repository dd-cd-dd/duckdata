<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink, palette } from "../../../palette";
  import {
    formatCompact,
    formatCompactShort,
    formatCount,
    formatDollars,
    formatDollarsShort,
    formatRatio,
    formatShare,
  } from "../format";
  import { textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { type Industry, type Ladder } from "./load";

  let { ladder }: { ladder: Ladder } = $props();

  let width = $state(0);
  // The histogram's job counts sit in the gutter left of its first bar.
  const pad = { top: 26, right: 16, left: 34, bottom: 44 } as const;
  const HIST = 110;
  const GAP = 22;

  // Pay steps a quarter of a doubling wide, equal on the log axis; step 0 starts at $25K.
  const step = (pay: number): number => Math.floor(4 * Math.log2(pay / 25_000));
  const edge = (n: number): number => 25_000 * 2 ** (n / 4);
  const bins = $derived.by(() => {
    const steps = ladder.industries.map((i) => step(i.pay));
    const first = Math.min(...steps);
    return Array.from({ length: Math.max(...steps) - first + 1 }, (_, k) => {
      const inside = ladder.industries.filter((_, i) => steps[i] === first + k);
      return {
        lo: edge(first + k),
        hi: edge(first + k + 1),
        inside,
        jobs: inside.reduce((s, i) => s + i.jobs, 0),
      };
    });
  });
  const x = $derived(
    scaleLog()
      .domain([
        Math.min(...bins.map((b) => b.lo)) / 1.03,
        Math.max(...bins.map((b) => b.hi)) * 1.03,
      ])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ticks = $derived(
    Array.from({ length: 8 }, (_, d) => edge(4 * (d - 1))).filter(
      (t) => x(t) >= pad.left && x(t) <= width - pad.right,
    ),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(...bins.map((b) => b.jobs))])
      .nice(2)
      .range([pad.top + HIST, pad.top]),
  );

  // Circle area is jobs; the largest circle's radius is 18 to 40 px, by the width.
  const most = $derived(Math.max(...ladder.industries.map((i) => i.jobs)));
  const radius = (jobs: number): number =>
    Math.min(40, Math.max(18, width * 0.033)) * Math.sqrt(jobs / most);

  // A packed strip: largest circle first, each at its exact pay and at the height nearest the
  // middle line where it touches nothing already placed.
  interface Dot {
    readonly i: Industry;
    readonly x: number;
    readonly r: number;
    readonly dy: number;
  }
  const dots = $derived.by((): Dot[] => {
    const placed: Dot[] = [];
    for (const i of ladder.industries.toSorted((a, b) => b.jobs - a.jobs)) {
      const [cx, r] = [x(i.pay), radius(i.jobs)];
      const blocked = placed.flatMap((p): [number, number][] => {
        const d = r + p.r + 1;
        const dx = Math.abs(cx - p.x);
        if (dx >= d) return [];
        const h = Math.sqrt(d * d - dx * dx);
        return [[p.dy - h, p.dy + h]];
      });
      const free = (c: number): boolean =>
        blocked.every(([a, b]) => c <= a + 1e-6 || c >= b - 1e-6);
      const dy =
        [0, ...blocked.flat()].toSorted((a, b) => Math.abs(a) - Math.abs(b)).find(free) ?? 0;
      placed.push({ i, x: cx, r, dy });
    }
    return placed;
  });
  const mid = $derived(pad.top + HIST + GAP - Math.min(...dots.map((d) => d.dy - d.r)));
  const height = $derived(mid + Math.max(...dots.map((d) => d.dy + d.r)) + 8 + pad.bottom);

  // The circles large enough to carry a name, where it fits.
  const NAMES: Readonly<Record<string, string>> = { "7225": "Restaurants", "6221": "Hospitals" };

  // What the pointer or keyboard is on: an industry (index in pay order) or a pay step.
  let at = $state<{ industry?: number; bin?: number }>({});
  const dot = $derived(dots.find((d) => d.i === ladder.industries[at.industry ?? -1]));
  const bin = $derived(at.bin === undefined ? undefined : bins[at.bin]);

  function point(e: PointerEvent & { readonly currentTarget: HTMLElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    if (py <= pad.top + HIST) {
      at = { bin: bins.findIndex((b) => b.jobs > 0 && px >= x(b.lo) && px < x(b.hi)) };
      return;
    }
    let best: Dot | undefined;
    let gap = 6;
    for (const d of dots) {
      const g = Math.hypot(px - d.x, py - (mid + d.dy)) - d.r;
      if (g < gap) [best, gap] = [d, g];
    }
    at = best ? { industry: ladder.industries.indexOf(best.i) } : {};
  }
  const clear = () => {
    at = {};
  };

  function key(e: KeyboardEvent) {
    const last = ladder.industries.length - 1;
    const up = at.industry ?? -1;
    const down = at.industry ?? last + 1;
    const steps: Readonly<Record<string, number>> = {
      ArrowRight: up + 1,
      ArrowUp: up + 1,
      ArrowLeft: down - 1,
      ArrowDown: down - 1,
      PageUp: up + 10,
      PageDown: down - 10,
      Home: 0,
      End: last,
    };
    const to = steps[e.key];
    if (to !== undefined) at = { industry: Math.min(last, Math.max(0, to)) };
    else if (e.key === "Escape") clear();
    else return;
    e.preventDefault();
  }

  const rank = $derived(
    `pay rank ${String(ladder.industries.length - (at.industry ?? 0))} of ${String(ladder.industries.length)}`,
  );
</script>

<div class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1 mark-label text-secondary">
  {#each [100_000, 1_000_000] as jobs (jobs)}
    {@const r = radius(jobs)}
    <svg width={2 * r + 2} height={2 * r + 2} aria-hidden="true">
      <circle cx={r + 1} cy={r + 1} {r} fill="none" stroke={ink.secondary} />
    </svg>
    <span class="mr-2">{formatCompactShort(jobs)} jobs</span>
  {/each}
</div>

<div
  class="font-chart relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Private industries by average pay per job"
  aria-valuemin={0}
  aria-valuemax={ladder.industries.length - 1}
  aria-valuenow={at.industry ?? 0}
  aria-valuetext={dot
    ? `${dot.i.name}: ${formatCount(dot.i.jobs)} jobs at ${formatDollars(dot.i.pay)} a job, ${rank}`
    : "Industries by average pay per job; left and right step through them"}
  onkeydown={key}
  onblur={clear}
  onpointerdown={point}
  onpointermove={point}
  onpointercancel={clear}
  onpointerleave={(e) => {
    if (e.pointerType !== "touch") clear();
  }}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each ticks as t (t)}
        <line x1={x(t)} x2={x(t)} y1={pad.top} y2={height - pad.bottom} stroke={ink.hairline} />
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatDollarsShort(t)}</text
        >
      {/each}
      <line x1={pad.left} x2={width - pad.right} y1={y(0)} y2={y(0)} stroke={ink.axis} />
      {#each y.ticks(2) as t (t)}
        <text x={pad.left - 4} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatCompactShort(t)}</text
        >
      {/each}
      {#each bins as b (b.lo)}
        <rect
          x={x(b.lo) + 1}
          y={y(b.jobs)}
          width={Math.max(0, x(b.hi) - x(b.lo) - 2)}
          height={y(0) - y(b.jobs)}
          fill={b === bin ? ink.mixed : ink.axis}
        />
      {/each}
      <text x={0} y={12} class="axis-title">Jobs</text>
      <text x={width - pad.right} y={height - 6} text-anchor="end" class="axis-title"
        >Average pay per job</text
      >

      <line
        x1={x(ladder.total.pay)}
        x2={x(ladder.total.pay)}
        y1={pad.top - 6}
        y2={height - pad.bottom}
        stroke={ink.primary}
      />
      <text
        x={x(ladder.total.pay)}
        y={pad.top - 10}
        text-anchor="middle"
        class="mark-label"
        fill={ink.primary}>Private average {formatDollarsShort(ladder.total.pay)}</text
      >

      {#each dots as d (d.i.code)}
        {@const name = NAMES[d.i.code]}
        <circle
          cx={d.x}
          cy={mid + d.dy}
          r={d.r}
          fill={d.i.family.color}
          stroke={ink.surface}
          stroke-width="0.5"
          opacity={bin === undefined || bin.inside.includes(d.i) ? 1 : 0.2}
        />
        {#if name && textWidth(name, TEXT.markLabel) + 4 <= 2 * d.r}
          <text
            x={d.x}
            y={mid + d.dy}
            dy="0.34em"
            text-anchor="middle"
            fill={palette.marker_color}
            class="mark-label">{name}</text
          >
        {/if}
      {/each}

      {#if dot}
        <circle
          cx={dot.x}
          cy={mid + dot.dy}
          r={dot.r + 2}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
        />
      {/if}
    </svg>

    {#if dot}
      <Tip
        title={dot.i.name}
        swatch={dot.i.family.color}
        sub="NAICS {dot.i.code} · {dot.i.family.label}"
        facts={[
          { label: "Average pay per job", value: formatDollars(dot.i.pay), strong: true },
          { label: "Jobs", value: formatCount(dot.i.jobs), strong: true },
          { label: "Establishments", value: formatCount(dot.i.establishments) },
        ]}
        note="{formatRatio(dot.i.pay / ladder.total.pay)} the private average; {rank}"
        top={dot.dy > 0 ? undefined : mid + dot.dy + dot.r + 6}
        bottom={dot.dy > 0 ? height - (mid + dot.dy - dot.r - 6) : undefined}
        left={dot.x - 144}
        width={288}
      />
    {:else if bin}
      <Tip
        title="{formatDollarsShort(bin.lo)} to {formatDollarsShort(bin.hi)} a job"
        sub="{formatCompact(bin.jobs)} jobs, {formatShare(
          bin.jobs,
          ladder.total.jobs,
        )} of private jobs"
        facts={bin.inside
          .toSorted((a, b) => b.jobs - a.jobs)
          .slice(0, 3)
          .map((i) => ({ label: i.name, value: formatCompact(i.jobs) }))}
        note={bin.inside.length > 3
          ? `The three largest of ${String(bin.inside.length)} industries`
          : undefined}
        top={pad.top + HIST + 6}
        left={(x(bin.lo) + x(bin.hi)) / 2 - 144}
        width={288}
      />
    {/if}
  {/if}
</div>
