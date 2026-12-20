<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatPercent, formatPoints } from "../format";
  import Tip from "../Tip.svelte";
  import { BASE, type Lines } from "./model";

  // The country's line and the same with the 1990 industry mix, on a scale that shows their gap.
  let { lines }: { lines: Lines } = $props();

  // Both lines are the same measure, solid and dashed, so only the gap between them is coloured.
  const YELLOW = palette.categorical[1];
  let width = $state(0);
  const height = 400;
  const [top, bottom, left, right] = [12, 26, 36, 10];
  const last = $derived(lines.years.length - 1);
  const xEnd = $derived(Math.max(left + 1, width - right));
  const x = $derived(
    scaleLinear()
      .domain([lines.years[0] ?? BASE, lines.years[last] ?? BASE])
      .range([left, xEnd]),
  );
  const values = $derived([...lines.total, ...lines.fixed]);
  const y = $derived(
    scaleLinear()
      .domain([
        Math.floor(Math.min(...values) * 20) / 20,
        Math.max(0.55, Math.ceil(Math.max(...values) * 20) / 20),
      ])
      .range([height - bottom, top]),
  );
  const xs = $derived(lines.years.map((year) => x(year)));
  const path = (v: readonly number[], from = 0) =>
    v
      .slice(from)
      .map((s, i) => `${i === 0 ? "M" : "L"}${(xs[i + from] ?? 0).toFixed(1)},${y(s).toFixed(1)}`)
      .join("");
  // The gap after BASE: along the actual line, back along the counterfactual.
  const gap = $derived(
    `${path(lines.total, lines.base)}${lines.fixed
      .map((s, i) => [s, i] as const)
      .slice(lines.base)
      .reverse()
      .map(([s, i]) => `L${(xs[i] ?? 0).toFixed(1)},${y(s).toFixed(1)}`)
      .join("")}Z`,
  );
  const yearTicks = $derived(lines.years.filter((year) => year % (width >= 520 ? 10 : 20) === 0));

  /** The year index under the pointer or the keyboard. */
  let at = $state<number | undefined>(undefined);
  function point(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const year = x.invert(e.clientX - e.currentTarget.getBoundingClientRect().left);
    at = lines.years.reduce(
      (b, yr, k) => (Math.abs(yr - year) < Math.abs((lines.years[b] ?? 0) - year) ? k : b),
      0,
    );
  }
  function key(e: KeyboardEvent) {
    const steps: Readonly<Record<string, number>> = {
      ArrowLeft: (at ?? last) - 1,
      ArrowRight: (at ?? last) + 1,
      Home: 0,
      End: last,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    at = Math.max(0, Math.min(last, to));
  }
</script>

<div bind:clientWidth={width} class="font-chart relative">
  <svg
    {width}
    {height}
    role="slider"
    aria-label="Year: women's share of all payroll jobs, and the same with the {BASE} industry mix"
    aria-valuemin={lines.years[0]}
    aria-valuemax={lines.years[last]}
    aria-valuenow={lines.years[at ?? last]}
    aria-valuetext="{lines.years[at ?? last]}: {formatPercent(
      lines.total[at ?? last] ?? 0,
    )} of all jobs, {formatPercent(lines.fixed[at ?? last] ?? 0)} with the {BASE} mix"
    class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    tabindex="0"
    onpointermove={point}
    onpointerleave={() => (at = undefined)}
    onkeydown={key}
    onfocus={() => (at ??= last)}
    onblur={() => (at = undefined)}
  >
    <g font-size={11} fill={ink.secondary} class="tabular-nums">
      {#each y.ticks(6) as t (t)}
        <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text x={left - 6} y={y(t) + 4} text-anchor="end">{Math.round(t * 100)}%</text>
      {/each}
      <line x1={left} x2={xEnd} y1={y.range()[0]} y2={y.range()[0]} stroke={ink.axis} />
      {#each yearTicks as year (year)}
        <text x={x(year)} y={height - 8} text-anchor="middle">{year}</text>
      {/each}
    </g>
    <line x1={left} x2={xEnd} y1={y(0.5)} y2={y(0.5)} stroke={ink.axis} />
    <text x={left + 4} y={y(0.5) - 5} font-size={11} fill={ink.secondary}>half</text>
    <line x1={x(BASE)} x2={x(BASE)} y1={top} y2={y.range()[0]} stroke={ink.axis} />

    <path d={gap} fill={YELLOW} />
    <path
      d={path(lines.fixed)}
      fill="none"
      stroke={ink.primary}
      stroke-width={2}
      stroke-dasharray="5 4"
      stroke-linejoin="round"
    />
    <path
      d={path(lines.total)}
      fill="none"
      stroke={ink.primary}
      stroke-width={2.5}
      stroke-linejoin="round"
    />
    <circle
      cx={x(BASE)}
      cy={y(lines.total[lines.base] ?? 0)}
      r={4}
      fill={ink.primary}
      stroke={ink.primary}
    />

    {#if width >= 420}
      {@const mid = lines.base + Math.round((last - lines.base) * 0.62)}
      <text
        x={xs[mid] ?? 0}
        y={(y(lines.total[mid] ?? 0) + y(lines.fixed[mid] ?? 0)) / 2 + 4}
        text-anchor="middle"
        font-size={11}
        fill={ink.primary}>the moving mix</text
      >
    {/if}
    <g font-size={12} fill={ink.primary} text-anchor="end">
      <text x={xEnd} y={y(lines.total[last] ?? 0) - 9} font-weight={600}
        >All payroll jobs {formatPercent(lines.total[last] ?? 0)}</text
      >
      <text x={xEnd} y={y(lines.fixed[last] ?? 0) + 18}
        >With the {BASE} industry mix {formatPercent(lines.fixed[last] ?? 0)}</text
      >
    </g>

    {#if at !== undefined}
      {@const cx = xs[at] ?? 0}
      <line x1={cx} x2={cx} y1={top} y2={y.range()[0]} stroke={ink.primary} stroke-opacity={0.35} />
      {#each [lines.total[at] ?? 0, lines.fixed[at] ?? 0] as v, k (k)}
        <circle {cx} cy={y(v)} r={4} fill={ink.primary} stroke={ink.primary} />
      {/each}
    {/if}
  </svg>

  {#if at !== undefined}
    {@const cx = xs[at] ?? 0}
    {@const [total, fixed] = [lines.total[at] ?? 0, lines.fixed[at] ?? 0]}
    <Tip
      title={String(lines.years[at] ?? "")}
      facts={[
        { label: "All payroll jobs", value: formatPercent(total), strong: true },
        {
          label: `With the ${String(BASE)} industry mix`,
          value: formatPercent(fixed),
          strong: true,
        },
        { label: "Due to the mix", value: formatPoints(total - fixed, true) },
      ]}
      at={{ top: 8, left: cx > width / 2 ? cx - 268 : cx + 12 }}
    />
  {/if}
</div>
