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
  import Tip from "../Tip.svelte";
  import { COLOURS, NOTES, histogram, type Bin, type County, type Places } from "./load";

  let {
    places,
    mark = "",
  }: {
    places: Places;
    /** The two-digit FIPS code of a state whose counties to ring, "" for none. */
    mark?: string;
  } = $props();

  let width = $state(0);
  const height = $derived(width < 640 ? 460 : 540);
  /** The margins' depth (the pay margin's is MS), and the gap between them and the scatter. */
  const M = 56;
  const MS = 72;
  const G = 6;
  const pad = { top: 4, right: 8, bottom: 44, left: 48 } as const;
  const plot = $derived({
    left: pad.left,
    right: Math.max(pad.left + 1, width - pad.right - MS - G),
    top: pad.top + M + G,
    bottom: height - pad.bottom,
  });

  const counties = $derived(places.counties);
  const [lo, hi] = $derived([counties.at(-1)?.jobs ?? 1, counties[0]?.jobs ?? 1]);
  const pays = $derived(counties.map((c) => c.pay));
  const x = $derived(
    scaleLog()
      .domain([lo / 1.4, hi * 1.4])
      .range([plot.left, plot.right]),
  );
  const y = $derived(
    scaleLog()
      .domain([Math.min(...pays) / 1.06, Math.max(...pays) * 1.06])
      .range([plot.bottom, plot.top]),
  );
  const within = (ticks: readonly number[], [a, b]: number[]) =>
    ticks.filter((t) => t >= (a ?? 0) && t <= (b ?? 0));
  const xTicks = $derived(within([100, 1e3, 1e4, 1e5, 1e6], x.domain()));
  const yTicks = $derived(within([25e3, 50e3, 100e3, 200e3], y.domain()));
  const big = (c: County): boolean => c.rank <= places.half;
  const dots = $derived(counties.map((c) => ({ c, cx: x(c.jobs), cy: y(c.pay), big: big(c) })));
  const fitAt = (jobs: number): number =>
    Math.exp(places.fit.intercept + places.fit.slope * Math.log(jobs));
  const usY = $derived(y(places.us.pay));
  // The margins: a quarter decade of jobs and a sixteenth of a decade of pay (15%) per bin.
  const top = $derived(histogram(places, (c) => c.jobs, 0.25));
  const side = $derived(histogram(places, (c) => c.pay, 1 / 16));
  /** A margin bar's depth in px. */
  const depth = (share: number, max: number, room = M): number => (share / max) * (room - 4);
  /** The counties' line along the top margin, as a step path over the bins. */
  const topLine = $derived(
    top.bins
      .map((b, i) => {
        const yy = pad.top + M - depth(b.counties, top.max);
        return `${i === 0 ? `M${String(x(b.lo))},${String(pad.top + M)}V` : "V"}${String(yy)}H${String(x(b.hi))}`;
      })
      .join("") + `V${String(pad.top + M)}`,
  );
  const sideLine = $derived(
    side.bins
      .map((b, i) => {
        const xx = plot.right + G + depth(b.counties, side.max, MS);
        return `${i === 0 ? `M${String(plot.right + G)},${String(y(b.lo))}H` : "H"}${String(xx)}V${String(y(b.hi))}`;
      })
      .join("") + `H${String(plot.right + G)}`,
  );
  let svg = $state<SVGSVGElement>();
  /** What the pointer or keyboard is on: a county's dot, or a bin of the jobs or the pay margin. */
  let active = $state<
    | { readonly kind: "county"; readonly c: County }
    | { readonly kind: "jobs" | "pay"; readonly bin: Bin }
  >();
  const at = $derived(
    active?.kind === "county"
      ? { c: active.c, cx: x(active.c.jobs), cy: y(active.c.pay) }
      : undefined,
  );

  /** In a margin, its bin under the pointer; in the scatter, the nearest dot within 24 px. */
  function pick(event: PointerEvent) {
    const box = svg?.getBoundingClientRect();
    if (box === undefined) return;
    const [px, py] = [event.clientX - box.left, event.clientY - box.top];
    if (py < plot.top - G / 2 || px > plot.right + G / 2) {
      const bin =
        py < plot.top - G / 2
          ? top.bins.find((b) => x(b.lo) <= px && px < x(b.hi))
          : side.bins.find((b) => y(b.hi) <= py && py < y(b.lo));
      active = bin && { kind: py < plot.top - G / 2 ? "jobs" : "pay", bin };
      return;
    }
    let best: County | undefined;
    let bestD = 24 ** 2;
    for (const d of dots) {
      const dist = (d.cx - px) ** 2 + (d.cy - py) ** 2;
      if (dist < bestD) [best, bestD] = [d.c, dist];
    }
    active = best && { kind: "county", c: best };
  }
  /** Arrow keys step through the counties by size; Home and End jump to the largest and smallest. */
  function step(event: KeyboardEvent) {
    const i = active?.kind === "county" ? active.c.rank - 1 : -1;
    const next =
      event.key === "ArrowRight" || event.key === "ArrowUp"
        ? Math.max(0, i - 1)
        : event.key === "ArrowLeft" || event.key === "ArrowDown"
          ? Math.min(counties.length - 1, i + 1)
          : event.key === "Home"
            ? 0
            : event.key === "End"
              ? counties.length - 1
              : undefined;
    if (next === undefined) return;
    event.preventDefault();
    const c = counties[next];
    active = c && { kind: "county", c };
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      bind:this={svg}
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Counties by size: scatter of {formatCount(
        counties.length,
      )} counties, jobs against average pay. Arrow keys step through them from the largest."
      aria-valuemin={1}
      aria-valuemax={counties.length}
      aria-valuenow={at?.c.rank ?? 0}
      aria-valuetext={at
        ? `${at.c.name}: ${formatCount(at.c.jobs)} jobs, ${formatDollars(at.c.pay)} average pay`
        : "none selected"}
      class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      onpointermove={pick}
      onpointerleave={() => (active = undefined)}
      onkeydown={step}
      onblur={() => (active = undefined)}
    >
      {#each xTicks as t (t)}
        <line x1={x(t)} x2={x(t)} y1={plot.top} y2={plot.bottom} stroke={ink.hairline} />
        <text x={x(t)} y={plot.bottom + 16} text-anchor="middle" class="tick"
          >{formatCompactShort(t)}</text
        >
      {/each}
      {#each yTicks as t (t)}
        <line x1={plot.left} x2={plot.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text x={plot.left - 6} y={y(t) + 4} text-anchor="end" class="tick"
          >{formatDollarsShort(t)}</text
        >
      {/each}
      <line x1={plot.left} x2={plot.right} y1={plot.bottom} y2={plot.bottom} stroke={ink.axis} />
      <text x={plot.right} y={height - 6} text-anchor="end" class="axis-title"
        >Jobs in the county</text
      >

      <!-- Margins: jobs as bars, counties as a black line over them. -->
      <g pointer-events="none">
        {#each top.bins as b (b.lo)}
          {@const w = Math.max(0, x(b.hi) - x(b.lo) - 1)}
          <rect
            x={x(b.lo) + 0.5}
            y={pad.top + M - depth(b.rest, top.max)}
            width={w}
            height={depth(b.rest, top.max)}
            fill={COLOURS.rest}
          />
          <rect
            x={x(b.lo) + 0.5}
            y={pad.top + M - depth(b.rest + b.big, top.max)}
            width={w}
            height={depth(b.big, top.max)}
            fill={COLOURS.big}
          />
        {/each}
        {#each side.bins as b (b.lo)}
          {@const h = Math.max(0, y(b.lo) - y(b.hi) - 1)}
          <rect
            x={plot.right + G}
            y={y(b.hi) + 0.5}
            width={depth(b.rest, side.max, MS)}
            height={h}
            fill={COLOURS.rest}
          />
          <rect
            x={plot.right + G + depth(b.rest, side.max, MS)}
            y={y(b.hi) + 0.5}
            width={depth(b.big, side.max, MS)}
            height={h}
            fill={COLOURS.big}
          />
        {/each}
        <path d={topLine} fill="none" stroke={ink.tinted} stroke-width="1.5" />
        <path d={sideLine} fill="none" stroke={ink.tinted} stroke-width="1.5" />
        {#if active?.kind === "jobs"}
          <rect
            x={x(active.bin.lo)}
            y={pad.top}
            width={x(active.bin.hi) - x(active.bin.lo)}
            height={M}
            fill={ink.primary}
            fill-opacity="0.06"
          />
        {:else if active?.kind === "pay"}
          <rect
            x={plot.right + G}
            y={y(active.bin.hi)}
            width={MS}
            height={y(active.bin.lo) - y(active.bin.hi)}
            fill={ink.primary}
            fill-opacity="0.06"
          />
        {/if}
        <line x1={plot.left} x2={plot.right} y1={pad.top + M} y2={pad.top + M} stroke={ink.axis} />
        <line
          x1={plot.right + G}
          x2={plot.right + G}
          y1={plot.top}
          y2={plot.bottom}
          stroke={ink.axis}
        />
      </g>

      <line x1={plot.left} x2={plot.right} y1={usY} y2={usY} stroke={ink.mixed} stroke-width="1" />
      <g pointer-events="none">
        {#each dots as d (d.c.code)}
          <circle
            cx={d.cx}
            cy={d.cy}
            r={d.big ? 3.5 : 2.5}
            fill={d.big ? COLOURS.big : COLOURS.rest}
            stroke={ink.surface}
            stroke-width={d.big ? 0.5 : 0.3}
          />
        {/each}
      </g>
      <g fill="none" stroke={ink.primary} stroke-width="1.25" pointer-events="none">
        {#each mark === "" ? [] : dots.filter((d) => d.c.code.startsWith(mark)) as d (d.c.code)}
          <circle cx={d.cx} cy={d.cy} r={d.big ? 5 : 4} />
        {/each}
      </g>
      <line
        x1={x(lo)}
        x2={x(hi)}
        y1={y(fitAt(lo))}
        y2={y(fitAt(hi))}
        stroke={ink.primary}
        stroke-width="2"
        stroke-linecap="round"
      />
      <g
        stroke={ink.surface}
        stroke-width="3"
        stroke-linejoin="round"
        paint-order="stroke"
        pointer-events="none"
      >
        <text x={plot.left + 6} y={usY - 5} class="mark-label" fill={ink.primary}>US average</text>
        <text x={plot.left + 6} y={plot.top + 14} class="axis-title">Average pay per job</text>
      </g>
      {#if at}
        <circle
          cx={at.cx}
          cy={at.cy}
          r="6"
          fill="none"
          stroke={ink.primary}
          stroke-width="2"
          pointer-events="none"
        />
      {/if}
    </svg>
    {#if active !== undefined && active.kind !== "county"}
      {@const b = active.bin}
      {@const jobs = active.kind === "jobs"}
      {@const flip = !jobs || x(b.lo) >= width - 260}
      <Tip
        title="Counties of {jobs
          ? `${formatCount(Math.ceil(b.lo))} to ${formatCount(Math.floor(b.hi))} jobs`
          : `${formatDollars(Math.ceil(b.lo))} to ${formatDollars(Math.floor(b.hi))} average pay`}"
        facts={[
          { label: "Share of jobs", value: formatPercent(b.big + b.rest, 1), strong: true },
          { label: "Share of counties", value: formatPercent(b.counties, 1) },
          { label: "Counties", value: formatCount(b.n) },
        ]}
        left={flip ? undefined : x(b.hi) + 8}
        right={flip ? width - (jobs ? x(b.lo) : plot.right) + 8 : undefined}
        top={jobs ? pad.top + M + 4 : Math.max(0, y(b.hi) - 20)}
        width="w-56"
      />
    {/if}
    {#if at}
      {@const left = at.cx > width - 260}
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
          { label: "Pay vs US average", value: formatChange(at.c.pay / places.us.pay - 1, 0) },
          { label: "Pay vs the line", value: formatChange(at.c.vsFit - 1, 0) },
        ]}
        left={left ? undefined : at.cx + 14}
        right={left ? width - at.cx + 14 : undefined}
        top={Math.max(0, at.cy - 40)}
        width="w-60"
      />
    {/if}
  {/if}
</div>
