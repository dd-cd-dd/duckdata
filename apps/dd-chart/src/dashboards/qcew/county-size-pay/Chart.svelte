<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import {
    formatChange,
    formatCompactShort,
    formatCount,
    formatDollars,
    formatDollarsShort,
    formatPercent,
  } from "../format";
  import { MARKED, marked } from "../marked.svelte";
  import Tip from "../Tip.svelte";
  import { COLOURS, NOTES, histogram, type Bin, type County, type Places } from "./load";

  let { places }: { places: Places } = $props();

  let width = $state(0);
  const height = $derived(width < 640 ? 460 : 540);
  /** The depth of the margins over and beside the scatter, and their gap to it. */
  const DEPTH = { jobs: 56, pay: 72 } as const;
  const GAP = 6;
  const plot = $derived({
    left: 48,
    right: Math.max(49, width - DEPTH.pay - GAP - 8),
    top: DEPTH.jobs + GAP + 4,
    bottom: height - 44,
  });

  const counties = $derived(places.counties);
  // The margins: a quarter decade of jobs and a sixteenth of a decade of pay (15%) per bin.
  const byJobs = $derived(histogram(counties, (c) => c.jobs, 1 / 4));
  const byPay = $derived(histogram(counties, (c) => c.pay, 1 / 16));
  const x = $derived(scaleLog().domain([byJobs.lo, byJobs.hi]).range([plot.left, plot.right]));
  const y = $derived(scaleLog().domain([byPay.lo, byPay.hi]).range([plot.bottom, plot.top]));
  /** Both margins; `point` is where a value and a share of the total fall in one. */
  const margins = $derived([
    {
      ...byJobs,
      kind: "jobs",
      point: (v: number, share: number) =>
        [x(v), plot.top - GAP - (share / byJobs.max) * DEPTH.jobs] as const,
    },
    {
      ...byPay,
      kind: "pay",
      point: (v: number, share: number) =>
        [plot.right + GAP + (share / byPay.max) * DEPTH.pay, y(v)] as const,
    },
  ] as const);
  /** The corners of a bin's bar from one share to another. */
  const bar = (m: (typeof margins)[number], { lo, hi }: Bin, from: number, to: number): string =>
    [m.point(lo, from), m.point(lo, to), m.point(hi, to), m.point(hi, from)].join(" ");
  const dots = $derived(counties.map((c) => ({ c, cx: x(c.jobs), cy: y(c.pay) })));
  const ends = $derived([dots.at(-1), dots[0]].map((d) => d?.c.jobs ?? 1));

  /** What the pointer or keyboard is on: a county's dot, or a bin of the jobs or the pay margin. */
  let active = $state.raw<
    | { readonly kind: "county"; readonly c: County }
    | { readonly kind: "jobs" | "pay"; readonly bin: Bin }
  >();
  const at = $derived(active?.kind === "county" ? dots[active.c.rank - 1] : undefined);
  const clear = () => (active = undefined);

  /** In a margin, its bin under the pointer; in the scatter, the nearest dot within 24 px. */
  function pick(event: PointerEvent & { readonly currentTarget: SVGSVGElement }) {
    const box = event.currentTarget.getBoundingClientRect();
    const [px, py] = [event.clientX - box.left, event.clientY - box.top];
    const over = py < plot.top - GAP / 2;
    if (over || px > plot.right + GAP / 2) {
      const [m, value] = over ? [byJobs, x.invert(px)] : [byPay, y.invert(py)];
      const bin = m.bins.find((b) => b.lo <= value && value < b.hi);
      active = bin && { kind: over ? "jobs" : "pay", bin };
      return;
    }
    let best: County | undefined;
    let near = 24;
    for (const { c, cx, cy } of dots) {
      const distance = Math.hypot(cx - px, cy - py);
      if (distance < near) [best, near] = [c, distance];
    }
    active = best && { kind: "county", c: best };
  }
  /** The keys step through the counties by size, the largest first. */
  function step(event: KeyboardEvent) {
    const rank = at?.c.rank ?? 0;
    const keys: Readonly<Record<string, number>> = {
      ArrowRight: rank - 1,
      ArrowUp: rank - 1,
      ArrowLeft: rank + 1,
      ArrowDown: rank + 1,
      PageUp: rank - 100,
      PageDown: rank + 100,
      Home: 1,
      End: counties.length,
    };
    const to = keys[event.key];
    if (to === undefined) return;
    event.preventDefault();
    const c = counties[Math.max(1, Math.min(counties.length, to)) - 1];
    active = c && { kind: "county", c };
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Scatter of {formatCount(
        counties.length,
      )} counties, jobs against average pay. Arrow keys step through them from the largest."
      aria-valuemin={1}
      aria-valuemax={counties.length}
      aria-valuenow={at?.c.rank ?? 1}
      aria-valuetext={at
        ? `${at.c.name}: ${formatCount(at.c.jobs)} jobs, ${formatDollars(at.c.pay)} average pay`
        : "none selected"}
      class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      onpointerdown={pick}
      onpointermove={pick}
      onpointercancel={clear}
      onpointerleave={(event) => {
        if (event.pointerType !== "touch") clear();
      }}
      onkeydown={step}
      onblur={clear}
    >
      <!-- One white field for the scatter and both margins: the bars' blue is lost on a dark figure. -->
      <rect
        class="on-white"
        x={plot.left}
        width={width - 4 - plot.left}
        height={plot.bottom}
        fill={ink.surface}
      />
      {#each x.ticks(5) as t (t)}
        <line
          class="on-white"
          x1={x(t)}
          x2={x(t)}
          y1={plot.top}
          y2={plot.bottom}
          stroke={ink.hairline}
        />
        <text x={x(t)} y={plot.bottom + 16} text-anchor="middle" class="tick"
          >{formatCompactShort(t)}</text
        >
      {/each}
      {#each [25e3, 50e3, 100e3, 200e3, 400e3].filter((t) => t >= byPay.lo && t <= byPay.hi) as t (t)}
        <line
          class="on-white"
          x1={plot.left}
          x2={plot.right}
          y1={y(t)}
          y2={y(t)}
          stroke={ink.hairline}
        />
        <text x={plot.left - 6} y={y(t) + 4} text-anchor="end" class="tick"
          >{formatDollarsShort(t)}</text
        >
      {/each}
      <text x={plot.right} y={height - 6} text-anchor="end" class="axis-title"
        >Jobs in the county</text
      >

      <g class="on-white">
        <line x1={plot.left} x2={plot.right} y1={plot.bottom} y2={plot.bottom} stroke={ink.axis} />

        <!-- Margins: jobs as bars, counties as a line over them. -->
        {#each margins as m (m.kind)}
          {#each m.bins as b (b.lo)}
            <g stroke={ink.surface}>
              <polygon points={bar(m, b, 0, b.rest)} fill={COLOURS.rest} />
              <polygon points={bar(m, b, b.rest, b.rest + b.big)} fill={COLOURS.big} />
            </g>
          {/each}
          <polyline
            points={m.bins
              .flatMap((b) => [m.point(b.lo, b.counties), m.point(b.hi, b.counties)])
              .join(" ")}
            fill="none"
            stroke={ink.tinted}
            stroke-width="1.5"
          />
          {#if active?.kind === m.kind}
            <polygon points={bar(m, active.bin, 0, m.max)} fill={ink.primary} fill-opacity="0.06" />
          {/if}
          <polyline points={[m.point(m.lo, 0), m.point(m.hi, 0)].join(" ")} stroke={ink.axis} />
        {/each}

        <line
          x1={plot.left}
          x2={plot.right}
          y1={y(places.usPay)}
          y2={y(places.usPay)}
          stroke={ink.mixed}
        />
        {#each dots as { c, cx, cy } (c.code)}
          <circle
            {cx}
            {cy}
            r={c.big ? 3.5 : 2.5}
            fill={c.big ? COLOURS.big : COLOURS.rest}
            stroke={ink.surface}
            stroke-width={c.big ? 0.5 : 0.3}
          />
        {/each}
        {#each dots.filter((d) => d.c.code.slice(0, 2) === marked.state) as { c, cx, cy } (c.code)}
          <circle {cx} {cy} r={c.big ? 5 : 4} fill="none" stroke={MARKED} stroke-width="1.5" />
        {/each}
        <polyline
          points={ends.map((jobs) => [x(jobs), y(places.trend(jobs))]).join(" ")}
          stroke={ink.primary}
          stroke-width="2"
          stroke-linecap="round"
        />
        <g stroke={ink.surface} stroke-width="3" stroke-linejoin="round" paint-order="stroke">
          <text x={plot.left + 6} y={y(places.usPay) - 5} class="mark-label" fill={ink.primary}
            >US average {formatDollarsShort(places.usPay)}</text
          >
          <text x={plot.left + 6} y={plot.top + 14} class="axis-title">Average pay per job</text>
        </g>
        {#if at}
          <circle cx={at.cx} cy={at.cy} r="6" fill="none" stroke={ink.primary} stroke-width="2" />
        {/if}
      </g>
    </svg>
    {#if active !== undefined && active.kind !== "county"}
      {@const { lo, hi, ...b } = active.bin}
      {@const jobs = active.kind === "jobs"}
      <Tip
        title={jobs
          ? `Counties with ${formatCompactShort(lo)}–${formatCompactShort(hi)} jobs`
          : `Counties paying ${formatDollarsShort(lo)}–${formatDollarsShort(hi)}`}
        facts={[
          { label: "Share of jobs", value: formatPercent(b.big + b.rest, 1), strong: true },
          { label: "Share of counties", value: formatPercent(b.counties, 1) },
          { label: "Counties", value: formatCount(b.n) },
        ]}
        left={jobs ? x(hi) + 8 : plot.right - 232}
        top={jobs ? plot.top : Math.max(0, y(hi) - 20)}
        width={224}
      />
    {/if}
    {#if at}
      <!-- Over a dot low in the chart and under a high one, so it never covers the dot. -->
      {@const low = at.cy > height / 2}
      <Tip
        title={at.c.name}
        sub={NOTES.get(at.c.code)}
        facts={[
          { label: "Pay per job", value: formatDollars(at.c.pay), strong: true },
          { label: "Jobs", value: formatCount(at.c.jobs) },
          {
            label: "Size rank",
            value: `${formatCount(at.c.rank)} of ${formatCount(counties.length)}`,
          },
          { label: "Pay vs US average", value: formatChange(at.c.pay / places.usPay - 1, 0) },
          { label: "Pay vs trend", value: formatChange(at.c.pay / places.trend(at.c.jobs) - 1, 0) },
        ]}
        left={at.cx - 120}
        top={low ? undefined : at.cy + 14}
        bottom={low ? height - at.cy + 14 : undefined}
        width={240}
      />
    {/if}
  {/if}
</div>
