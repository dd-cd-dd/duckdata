<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatChange, formatCompact } from "../format";
  import { scrub } from "../scrub";
  import { BAND, JOBS, formatSize, type Pair } from "./load";

  // One pair of lines: establishments and jobs, each indexed to its first year, on a log scale, with
  // the band between them shaded by which one grew more. The gap is the change in average size. The
  // big one also names its lines and says the year in words.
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

  let width = $state(0);
  const { left, right, top, bottom } = $derived(
    big
      ? { left: 30, right: 100, top: 10, bottom: 22 }
      : { left: 28, right: 6, top: 8, bottom: dates ? 20 : 4 },
  );
  const last = $derived(years.length - 1);
  const x = $derived(
    scaleLinear()
      .domain([0, last])
      .range([left, Math.max(left + 1, width - right)]),
  );
  const y = $derived(
    scaleLog()
      .domain(domain)
      .range([height - bottom, top]),
  );
  const est = $derived(pair.establishmentsIndex);
  const jobs = $derived(pair.jobsIndex);
  const higher = $derived(est.map((v, i) => Math.max(v, jobs[i] ?? v)));
  /** The points of a line in each run of years between breaks. */
  const runs = (v: readonly number[]) =>
    [0, ...pair.breaks].map((from, k) =>
      v.slice(from, pair.breaks[k]).map((s, i) => `${x(from + i).toFixed(1)},${y(s).toFixed(1)}`),
    );
  const line = (v: readonly number[]) =>
    runs(v)
      .map((run) => `M${run.join("L")}`)
      .join("");
  /** The band from a line up to the higher of the two. */
  const band = (v: readonly number[]) => {
    const tops = runs(higher);
    return runs(v)
      .map((run, k) => `M${[...run, ...(tops[k] ?? []).reverse()].join("L")}Z`)
      .join("");
  };
  const ticks = $derived(
    [25, 50, 100, 200, 400, 800].filter((t) => t >= domain[0] && t <= domain[1]),
  );
  const dated = $derived(
    big
      ? years.filter((year) => year % (width < 480 ? 10 : 5) === 0)
      : years.filter((_, i) => dates && (i === 0 || i === last)),
  );
  const reading = $derived.by(() => {
    const i = at ?? last;
    const [e, j] = [est[i] ?? 100, jobs[i] ?? 100];
    const change = (ratio: number) => formatChange(ratio - 1, 0);
    return `${String(years[i] ?? "")}: ${formatCompact(pair.establishments[i] ?? 0)} establishments (${change(e / 100)}), ${formatCompact(pair.jobs[i] ?? 0)} jobs (${change(j / 100)}), ${formatSize(pair.sizes[i] ?? 0)} jobs per workplace (${change(j / e)})`;
  });
</script>

{#if big}<p class="mark-label mb-1 text-secondary tabular-nums">{reading}</p>{/if}
<div class="font-chart" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block touch-pan-y overflow-visible outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
      aria-label="Year: {big ? 'all' : pair.full} establishments and jobs"
      aria-valuetext={reading}
      {...scrub(x, [0, last], at, (i) => (at = i))}
      role="slider"
      tabindex={big ? 0 : -1}
    >
      {#each ticks as t (t)}
        <line
          x1={left}
          x2={x(last)}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 100 ? ink.axis : ink.hairline}
        />
        {#if axis}<text x={left - 5} y={y(t) + 4} text-anchor="end" class="tick">{t}</text>{/if}
      {/each}
      {#each dated as year (year)}
        {@const i = years.indexOf(year)}
        <text
          x={x(i)}
          y={height - 4}
          text-anchor={big ? "middle" : i === 0 ? "start" : "end"}
          class="tick">{year}</text
        >
      {/each}
      <path d={band(jobs)} fill={ink.primary} fill-opacity={BAND.smaller} />
      <path d={band(est)} fill={JOBS} fill-opacity={BAND.bigger} />
      <g fill="none" stroke-linejoin="round">
        <path d={line(jobs)} stroke={JOBS} stroke-width={big ? 2.5 : 1.5} />
        <path d={line(est)} stroke={ink.primary} stroke-width={big ? 2 : 1.5} />
      </g>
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
        <g class="mark-label" font-weight={600} fill={ink.primary}>
          <text x={x(last) + 8} y={y(est[last] ?? 100) + 4}>Establishments</text>
          <text x={x(last) + 8} y={y(jobs[last] ?? 100) + 4}>Jobs</text>
        </g>
      {/if}
    </svg>
  {/if}
</div>
