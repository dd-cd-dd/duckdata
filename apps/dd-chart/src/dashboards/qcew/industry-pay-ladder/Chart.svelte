<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import {
    formatCompact,
    formatCompactShort,
    formatCount,
    formatDollars,
    formatDollarsShort,
    formatShare,
  } from "../format";
  import { textWidth } from "../text";
  import Tip from "../Tip.svelte";
  import { HIGH, type Industry, type Ladder } from "./load";

  let { ladder }: { ladder: Ladder } = $props();

  const FONT = 11;

  let width = $state(0);
  // The histogram's job counts sit in the gutter left of its first bar.
  const pad = { top: 22, right: 14, left: 4, bottom: 24 } as const;
  const GUTTER = 34;
  const HIST = 110;
  const GAP = 22;

  // Bins a quarter of a doubling wide on the circles' log axis, edged at $25k.
  const BASE = 25_000;
  const PER_DOUBLING = 4;
  const lowPay = $derived(ladder.industries[0]?.pay ?? BASE);
  const highPay = $derived(ladder.industries.at(-1)?.pay ?? BASE * 2);
  const most = $derived(Math.max(...ladder.industries.map((i) => i.jobs)));
  // Circle area is jobs; the largest circle is 18 to 40 px across the radius, by the width.
  const rMax = $derived(Math.min(40, Math.max(18, width * 0.033)));
  const radius = (jobs: number): number => rMax * Math.sqrt(jobs / most);
  const domain = $derived<[number, number]>([
    Math.min(lowPay, BASE) / 1.03,
    Math.max(highPay, 16 * BASE) * 1.03,
  ]);
  const x = $derived(
    scaleLog()
      .domain(domain)
      .range([pad.left + GUTTER, Math.max(pad.left + GUTTER + 1, width - pad.right)]),
  );
  const ticks = $derived(
    Array.from({ length: 8 }, (_, d) => BASE * 2 ** (d - 1)).filter(
      (t) => t >= domain[0] && t <= domain[1],
    ),
  );

  const bins = $derived.by(() => {
    const from = Math.floor(PER_DOUBLING * Math.log2(lowPay / BASE));
    const to = Math.ceil(PER_DOUBLING * Math.log2(highPay / BASE));
    return Array.from({ length: Math.max(1, to - from) }, (_, n) => {
      const lo = BASE * 2 ** ((from + n) / PER_DOUBLING);
      const hi = BASE * 2 ** ((from + n + 1) / PER_DOUBLING);
      const inside = ladder.industries.filter((i) => i.pay >= lo && i.pay < hi);
      return { lo, hi, inside, jobs: inside.reduce((s, i) => s + i.jobs, 0) };
    });
  });
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(...bins.map((b) => b.jobs))])
      .nice(4)
      .range([pad.top + HIST, pad.top]),
  );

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
  const top = $derived(Math.min(0, ...dots.map((d) => d.dy - d.r)));
  const bottom = $derived(Math.max(0, ...dots.map((d) => d.dy + d.r)));

  // Labels, in the swarm's own coordinates (y from its middle line): inside every circle its short
  // name fits in; for the ten largest industries, the four best paid and the three largest paying
  // $200k or more that do not, beside, above or below the circle where that covers no circle or
  // label, else in a lane of rows above or below the swarm (the nearer side first) with a leader
  // line down or up to the circle.
  interface Label {
    readonly d: Dot;
    readonly x: number;
    readonly y: number;
    readonly inside: boolean;
    /** An in-circle label's second line, its jobs, where that fits too; else "". */
    readonly jobs: string;
    /** A lane label's row: negative above the swarm, positive below; 0 for any other label. */
    readonly row: number;
  }
  const ROW = FONT + 3;
  const labels = $derived.by((): Label[] => {
    const byJobs = ladder.industries.toSorted((a, b) => b.jobs - a.jobs);
    const named = new Set([
      ...byJobs.slice(0, 10),
      ...ladder.industries.slice(-4),
      ...byJobs.filter((i) => i.pay >= 200_000).slice(0, 3),
    ]);
    const H = FONT + 2;
    interface Box {
      readonly x0: number;
      readonly y0: number;
      readonly x1: number;
      readonly y1: number;
    }
    const boxes: Box[] = [];
    const clear = (b: Box): boolean =>
      boxes.every((o) => b.x1 + 2 < o.x0 || b.x0 > o.x1 + 2 || b.y1 < o.y0 || b.y0 > o.y1);
    const out: Label[] = [];
    const lane: { d: Dot; w: number; side: -1 | 1 }[] = [];
    for (const d of dots) {
      const w = textWidth(d.i.short, FONT);
      if (w + 4 <= 2 * d.r) {
        const jobs = `${formatCompact(d.i.jobs)} jobs`;
        const two = Math.max(w, textWidth(jobs, FONT)) + 4 <= 2 * Math.sqrt(d.r * d.r - H * H);
        out.push({ d, x: d.x, y: d.dy, inside: true, jobs: two ? jobs : "", row: 0 });
        boxes.push({ x0: d.x - w / 2, y0: d.dy - H / 2, x1: d.x + w / 2, y1: d.dy + H / 2 });
        continue;
      }
      if (!named.has(d.i)) continue;
      const spot = [
        { x0: d.x + d.r + 3, y0: d.dy - H / 2 },
        { x0: d.x - d.r - 3 - w, y0: d.dy - H / 2 },
        { x0: d.x - w / 2, y0: d.dy - d.r - 2 - H },
        { x0: d.x - w / 2, y0: d.dy + d.r + 2 },
      ]
        .map((s) => ({ ...s, x1: s.x0 + w, y1: s.y0 + H }))
        .find(
          (b) =>
            b.x0 >= 0 &&
            b.x1 <= width &&
            b.y0 >= top &&
            b.y1 <= bottom &&
            clear(b) &&
            dots.every((o) => {
              const nx = Math.min(Math.max(o.x, b.x0), b.x1);
              const ny = Math.min(Math.max(o.dy, b.y0), b.y1);
              return Math.hypot(o.x - nx, o.dy - ny) >= o.r + 1;
            }),
        );
      if (spot === undefined) lane.push({ d, w, side: d.dy > 0 ? 1 : -1 });
      else {
        out.push({ d, x: spot.x0, y: spot.y0 + H / 2, inside: false, jobs: "", row: 0 });
        boxes.push(spot);
      }
    }
    for (const { d, w, side } of lane.toSorted((a, b) => a.d.x - b.d.x)) {
      const x0 = Math.min(Math.max(0, d.x - w / 2), width - w);
      for (let row = 1; row <= 6; row++) {
        const [s, other] = row % 2 === 1 ? [side, -side] : [-side, side];
        const r = Math.ceil(row / 2) * (row % 2 === 1 ? s : other);
        const y = r < 0 ? top - 4 - (-r - 0.5) * ROW : bottom + 4 + (r - 0.5) * ROW;
        const box = { x0, y0: y - H / 2, x1: x0 + w, y1: y + H / 2 };
        if (!clear(box)) continue;
        out.push({ d, x: x0, y, inside: false, jobs: "", row: r });
        boxes.push(box);
        break;
      }
    }
    return out;
  });
  const above = $derived(Math.max(0, ...labels.map((l) => -l.row)));
  const under = $derived(Math.max(0, ...labels.map((l) => l.row)));
  const mid = $derived(pad.top + HIST + GAP + above * ROW - top);
  const height = $derived(mid + bottom + under * ROW + 8 + pad.bottom);

  const below = $derived(
    ladder.industries.filter((i) => i.pay < ladder.pay).reduce((s, i) => s + i.jobs, 0),
  );
  const high = $derived(ladder.industries.filter((i) => i.pay >= HIGH));
  const highJobs = $derived(high.reduce((s, i) => s + i.jobs, 0));
  const sizeKey = $derived([100_000, 1_000_000].filter((j) => j <= most));

  // What the pointer or keyboard is on: an industry (index in pay order) or a histogram bin.
  let at = $state<{ kind: "industry"; n: number } | { kind: "bin"; n: number }>();
  const hovered = $derived(at?.kind === "industry" ? ladder.industries[at.n] : undefined);
  const hoveredDot = $derived(hovered && dots.find((d) => d.i === hovered));
  const bin = $derived(at?.kind === "bin" ? bins[at.n] : undefined);

  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    if (py <= pad.top + HIST) {
      const n = bins.findIndex((b) => px >= x(b.lo) && px < x(b.hi));
      at = n < 0 ? undefined : { kind: "bin", n };
      return;
    }
    let best: Dot | undefined;
    let gap = 6;
    for (const d of dots) {
      const g = Math.hypot(px - d.x, py - (mid + d.dy)) - d.r;
      if (g < gap) [best, gap] = [d, g];
    }
    at =
      best === undefined ? undefined : { kind: "industry", n: ladder.industries.indexOf(best.i) };
  }

  const STEP: Readonly<Record<string, number>> = {
    ArrowRight: 1,
    ArrowUp: 1,
    ArrowLeft: -1,
    ArrowDown: -1,
    PageUp: 10,
    PageDown: -10,
  };
  function key(e: KeyboardEvent) {
    const last = ladder.industries.length - 1;
    const n = at?.kind === "industry" ? at.n : -1;
    const step = STEP[e.key];
    if (step !== undefined)
      at = {
        kind: "industry",
        n: Math.min(last, Math.max(0, n < 0 && step < 0 ? last : n + step)),
      };
    else if (e.key === "Home") at = { kind: "industry", n: 0 };
    else if (e.key === "End") at = { kind: "industry", n: last };
    else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const ordinal = (n: number): string =>
    n === 1
      ? ""
      : `${String(n)}${n % 10 === 2 && n % 100 !== 12 ? "nd" : n % 10 === 3 && n % 100 !== 13 ? "rd" : n % 10 === 1 && n % 100 !== 11 ? "st" : "th"} `;
  const rank = (n: number): string => {
    const total = ladder.industries.length;
    return n < total / 2
      ? `${ordinal(n + 1)}lowest paid of ${String(total)}`
      : `${ordinal(total - n)}highest paid of ${String(total)}`;
  };
  const valueText = $derived(
    hovered
      ? `${hovered.name}: ${formatCount(hovered.jobs)} jobs at ${formatDollars(hovered.pay)} a job, ${rank(at?.n ?? 0)}`
      : "Industries by average pay per job; left and right step through them",
  );
  const tipX = $derived(hoveredDot?.x ?? (bin === undefined ? 0 : (x(bin.lo) + x(bin.hi)) / 2));
  const tipY = $derived(hoveredDot ? mid + hoveredDot.dy + hoveredDot.r + 6 : pad.top + HIST + 6);
  const tipFlip = $derived(hoveredDot !== undefined && tipY > height - 140);
</script>

<div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#666]">
  {#each sizeKey as jobs (jobs)}
    <svg width={2 * radius(jobs) + 2} height={2 * radius(jobs) + 2} aria-hidden="true">
      <circle
        cx={radius(jobs) + 1}
        cy={radius(jobs) + 1}
        r={radius(jobs)}
        fill="none"
        stroke={ink.secondary}
      />
    </svg>
    <span class="mr-2">{formatCompactShort(jobs)} jobs</span>
  {/each}
  <span>circle area is jobs</span>
</div>

<div
  class="relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-[#191919]"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Private industries by average pay per job"
  aria-valuemin={0}
  aria-valuemax={ladder.industries.length - 1}
  aria-valuenow={at?.kind === "industry" ? at.n : 0}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (at = undefined)}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      <rect
        x={x(HIGH)}
        y={pad.top}
        width={Math.max(0, width - pad.right - x(HIGH))}
        height={height - pad.bottom - pad.top}
        fill={ink.wash}
      />
      <text x={x(HIGH) + 6} y={pad.top + 14} class="fill-[#191919] text-[11px]"
        >{formatDollarsShort(HIGH)} and up: {high.length} industries, {formatShare(
          highJobs,
          ladder.jobs,
        )} of jobs</text
      >
      {#each ticks as t (t)}
        <line x1={x(t)} x2={x(t)} y1={pad.top} y2={height - pad.bottom} stroke={ink.hairline} />
        <text
          x={x(t)}
          y={height - pad.bottom + 16}
          text-anchor="middle"
          class="fill-[#666] text-[11px] tabular-nums">{formatDollarsShort(t)}</text
        >
      {/each}
      {#each y.ticks(3) as t (t)}
        <line
          x1={pad.left + GUTTER}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.axis : ink.hairline}
        />
        <text
          x={pad.left + GUTTER - 4}
          y={y(t)}
          dy="0.32em"
          text-anchor="end"
          class="fill-[#666] text-[11px] tabular-nums">{formatCompactShort(t)}</text
        >
      {/each}
      {#each bins as b, n (b.lo)}
        {#if b.jobs > 0}
          <rect
            x={x(b.lo) + 1}
            y={y(b.jobs)}
            width={Math.max(0, x(b.hi) - x(b.lo) - 2)}
            height={y(0) - y(b.jobs)}
            fill={at?.kind === "bin" && at.n === n ? ink.mixed : ink.axis}
          />
        {/if}
      {/each}
      <text
        x={pad.left + GUTTER - 4}
        y={pad.top - 10}
        text-anchor="end"
        class="fill-[#666] text-[11px]">jobs</text
      >

      <line
        x1={x(ladder.pay)}
        x2={x(ladder.pay)}
        y1={pad.top - 6}
        y2={height - pad.bottom}
        stroke={ink.primary}
      />
      <text
        x={x(ladder.pay)}
        y={pad.top - 10}
        text-anchor="middle"
        class="fill-[#191919] text-[11px]"
        >Private average {formatDollars(ladder.pay)}: {formatShare(below, ladder.jobs)} of jobs are below
        it</text
      >

      {#each dots as d (d.i.code)}
        <circle
          cx={d.x}
          cy={mid + d.dy}
          r={d.r}
          fill={d.i.family.color}
          stroke={ink.surface}
          stroke-width="0.75"
          opacity={bin === undefined || (d.i.pay >= bin.lo && d.i.pay < bin.hi) ? 1 : 0.2}
        />
      {/each}
      {#each labels.filter((l) => l.row !== 0) as l (l.d.i.code)}
        <line
          x1={l.d.x}
          x2={l.d.x}
          y1={mid + l.d.dy + (l.row < 0 ? -l.d.r : l.d.r)}
          y2={mid + l.y + (l.row < 0 ? FONT / 2 : -FONT / 2)}
          stroke={ink.tinted}
          stroke-width="0.75"
        />
      {/each}
      {#each labels as l (l.d.i.code)}
        {#if l.inside}
          <text
            x={l.x}
            y={mid + l.y - (l.jobs === "" ? 0 : FONT / 2 + 1)}
            dy="0.34em"
            text-anchor="middle"
            fill={l.d.i.family.text}
            class="pointer-events-none text-[11px]"
            >{l.d.i.short}<tspan x={l.x} dy="1.2em">{l.jobs}</tspan></text
          >
        {:else}
          <text
            x={l.x}
            y={mid + l.y}
            dy="0.34em"
            fill={ink.primary}
            class="pointer-events-none stroke-white stroke-[3px] text-[11px] [paint-order:stroke]"
            >{l.d.i.short}</text
          >
        {/if}
      {/each}

      {#if hoveredDot}
        <circle
          cx={hoveredDot.x}
          cy={mid + hoveredDot.dy}
          r={hoveredDot.r + 2}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
        />
      {/if}

      <rect
        x={0}
        y={0}
        {width}
        height={height - pad.bottom}
        fill="transparent"
        role="presentation"
        onpointermove={point}
        onpointerleave={() => (at = undefined)}
      />
    </svg>

    {#if hovered !== undefined && at !== undefined}
      <Tip
        title={hovered.name}
        swatch={hovered.family.color}
        sub="NAICS {hovered.code} · {hovered.family.label}"
        facts={[
          { label: "Average pay per job", value: formatDollars(hovered.pay), strong: true },
          { label: "Jobs", value: formatCount(hovered.jobs), strong: true },
          { label: "Establishments", value: formatCount(hovered.establishments) },
        ]}
        note="{(hovered.pay / ladder.pay).toFixed(2)}× the private average; {rank(at.n)}"
        top={tipFlip ? undefined : tipY}
        bottom={tipFlip && hoveredDot
          ? height - (mid + hoveredDot.dy - hoveredDot.r - 6)
          : undefined}
        left={Math.min(Math.max(0, tipX - 144), Math.max(0, width - 288))}
        width="w-72"
      />
    {:else if bin !== undefined}
      <Tip
        title="{formatDollarsShort(bin.lo)} to {formatDollarsShort(bin.hi)} a job"
        sub="{formatCompact(bin.jobs)} jobs ({formatShare(bin.jobs, ladder.jobs)}) in {bin.inside
          .length} {bin.inside.length === 1 ? 'industry' : 'industries'}"
        note="Largest: {bin.inside
          .toSorted((a, b) => b.jobs - a.jobs)
          .slice(0, 3)
          .map((i) => `${i.short.toLowerCase()} ${formatCompact(i.jobs)}`)
          .join(', ')}"
        top={tipY}
        left={Math.min(Math.max(0, tipX - 144), Math.max(0, width - 288))}
        width="w-72"
      />
    {/if}
  {/if}
</div>
