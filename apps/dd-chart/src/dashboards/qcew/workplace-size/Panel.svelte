<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatChange, formatCompact } from "../format";
  import { BAND, JOBS, formatSize, type Pair } from "./load";

  // One pair of lines: establishments and jobs, each indexed to its first year, on a log scale, with
  // the band between them shaded by which one grew more. The gap is the change in average size.
  let {
    pair,
    years,
    domain,
    height,
    big = false,
    axis = true,
    dates = true,
    at = $bindable(),
  }: {
    pair: Pair;
    years: readonly number[];
    /** The index range every panel of a kind shares, so the same height is the same ratio. */
    domain: readonly [number, number];
    height: number;
    big?: boolean;
    /** Label the y ticks (the first panel of each row). */
    axis?: boolean;
    /** Label the first and last year (the last panel of each column). */
    dates?: boolean;
    /** The year index under the pointer, shared by every panel. */
    at: number | undefined;
  } = $props();

  const uid = $props.id();
  let width = $state(0);
  const { left, right, top, bottom } = $derived(
    big
      ? { left: 30, right: 100, top: 10, bottom: 22 }
      : { left: 28, right: 6, top: 8, bottom: dates ? 20 : 4 },
  );
  const n = $derived(years.length);
  const x = $derived(
    scaleLinear()
      .domain([0, n - 1])
      .range([left, Math.max(left + 1, width - right)]),
  );
  const y = $derived(
    scaleLog()
      .domain(domain)
      .range([height - bottom, top]),
  );
  const est = $derived(pair.establishmentsIndex);
  const jobs = $derived(pair.jobsIndex);
  /** Runs of year indexes between breaks: the lines are drawn run by run. */
  const runs = $derived(
    [0, ...pair.breaks].map((from, k) => ({ from, to: (pair.breaks[k] ?? n) - 1 })),
  );
  const points = (v: readonly number[], from: number, to: number) =>
    v.slice(from, to + 1).map((s, k) => `${x(from + k).toFixed(1)},${y(s).toFixed(1)}`);
  const line = (v: readonly number[], from: number, to: number) =>
    `M${points(v, from, to).join("L")}`;
  /** The band from one line to the other over a run, as a closed path. */
  const band = (from: number, to: number) =>
    `M${[...points(est, from, to), ...points(jobs, from, to).reverse()].join("L")}Z`;
  /** A clip region above (y smaller) or below the jobs line over a run. */
  const side = (from: number, to: number, edge: number) =>
    `${line(jobs, from, to)}L${x(to).toFixed(1)},${String(edge)}L${x(from).toFixed(1)},${String(edge)}Z`;
  const ticks = $derived(
    [25, 50, 100, 200, 400, 800].filter((t) => t >= domain[0] && t <= domain[1]),
  );
  const size = (i: number) => (pair.jobs[i] ?? 0) / (pair.establishments[i] ?? 1);
  const last = $derived(n - 1);
  const shown = $derived(at ?? last);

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
      Home: 0,
      End: n - 1,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    at = Math.max(0, Math.min(n - 1, to));
  }
</script>

<div class="font-chart" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block touch-none overflow-visible outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      role="slider"
      tabindex={big ? 0 : -1}
      aria-label={big
        ? "Year: all establishments and jobs, indexed to the first year"
        : `Year: ${pair.full} establishments and jobs`}
      aria-valuemin={0}
      aria-valuemax={n - 1}
      aria-valuenow={shown}
      aria-valuetext="{String(years[shown] ?? '')}: {formatCompact(
        pair.establishments[shown] ?? 0,
      )} establishments, {formatCompact(pair.jobs[shown] ?? 0)} jobs, {formatSize(
        size(shown),
      )} jobs per establishment"
      onpointermove={point}
      onpointerleave={() => (at = undefined)}
      onkeydown={key}
      onblur={() => (at = undefined)}
    >
      <defs>
        {#each runs as r (r.from)}
          <clipPath id="{uid}-above-{r.from}"><path d={side(r.from, r.to, 0)} /></clipPath>
          <clipPath id="{uid}-below-{r.from}"><path d={side(r.from, r.to, height)} /></clipPath>
        {/each}
      </defs>
      <g>
        {#each ticks as t (t)}
          <line
            x1={left}
            x2={x(n - 1)}
            y1={y(t)}
            y2={y(t)}
            stroke={t === 100 ? ink.axis : ink.hairline}
          />
          {#if axis}<text x={left - 5} y={y(t) + 4} text-anchor="end" class="tick">{t}</text>{/if}
        {/each}
        {#each !dates ? [] : big ? years.filter((yr) => yr % (width < 480 ? 10 : 5) === 0) : [years[0] ?? 0, years[n - 1] ?? 0] as yr (yr)}
          {@const i = years.indexOf(yr)}
          <text
            x={x(i)}
            y={height - 4}
            text-anchor={big ? "middle" : i === 0 ? "start" : "end"}
            class="tick">{yr}</text
          >
        {/each}
      </g>
      {#each runs as r (r.from)}
        <path
          d={band(r.from, r.to)}
          fill={ink.primary}
          fill-opacity={BAND.smaller}
          clip-path="url(#{uid}-above-{r.from})"
        />
        <path
          d={band(r.from, r.to)}
          fill={JOBS}
          fill-opacity={BAND.bigger}
          clip-path="url(#{uid}-below-{r.from})"
        />
        <path
          d={line(jobs, r.from, r.to)}
          fill="none"
          stroke={JOBS}
          stroke-width={big ? 2.5 : 1.5}
          stroke-linejoin="round"
        />
        <path
          d={line(est, r.from, r.to)}
          fill="none"
          stroke={ink.primary}
          stroke-width={big ? 2 : 1.5}
          stroke-linejoin="round"
        />
      {/each}
      {#each pair.breaks as b (b)}
        <text
          x={x(b - 0.5)}
          y={top + 8}
          class="mark-label"
          fill={ink.secondary}
          text-anchor={x(b) > width / 2 ? "end" : "start"}>{years[b]} break</text
        >
      {/each}
      {#if at !== undefined}
        <line x1={x(at)} x2={x(at)} y1={top} y2={height - bottom} stroke={ink.axis} />
        <circle cx={x(at)} cy={y(jobs[at] ?? 100)} r={3} fill={JOBS} />
        <circle cx={x(at)} cy={y(est[at] ?? 100)} r={3} fill={ink.primary} />
      {/if}
      {#if big}
        {@const e = est[shown] ?? 100}
        {@const j = jobs[shown] ?? 100}
        <!-- At a chosen year each line's label gains a second, its value. Such labels need 34px between
          them: push both apart about their middle. -->
        {@const push = Math.max(0, 34 - Math.abs(y(e) - y(j))) / 2}
        {@const apart = e >= j ? [-push, push] : [push, -push]}
        <g
          class="mark-label tabular-nums"
          stroke={ink.surface}
          stroke-width={3}
          stroke-linejoin="round"
          paint-order="stroke"
        >
          <text x={x(shown) + 8} y={y(e) + 4 + (apart[0] ?? 0)} fill={ink.primary}>
            <tspan font-weight={600}>Establishments</tspan>
            {#if at !== undefined}
              <tspan x={x(shown) + 8} dy={14} fill={ink.secondary}
                >{formatCompact(pair.establishments[shown] ?? 0)}, {formatChange(
                  e / 100 - 1,
                  0,
                )}</tspan
              >
            {/if}
          </text>
          <text x={x(shown) + 8} y={y(j) + 4 + (apart[1] ?? 0)} fill={ink.primary}>
            <tspan font-weight={600}>Jobs</tspan>
            {#if at !== undefined}
              <tspan x={x(shown) + 8} dy={14} fill={ink.secondary}
                >{formatCompact(pair.jobs[shown] ?? 0)}, {formatChange(j / 100 - 1, 0)}</tspan
              >
            {/if}
          </text>
        </g>
      {/if}
    </svg>
  {/if}
</div>
