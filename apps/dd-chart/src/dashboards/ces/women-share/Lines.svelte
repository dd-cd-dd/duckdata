<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatPercent, formatPoints } from "../format";
  import Tip from "../Tip.svelte";
  import { BASE, type Lines, type Year } from "./model";

  // The country's line and the same with the 1990 industry mix, on a scale that shows their gap.
  let { lines }: { lines: Lines } = $props();

  let width = $state(0);
  const height = 400;
  const [top, bottom, left, right] = [32, 26, 36, 10];
  const xEnd = $derived(width - right);
  const [first, base, latest] = $derived(lines.marks);
  const x = $derived(
    scaleLinear().domain([first.year, latest.year]).range([left, xEnd]).clamp(true),
  );
  const values = $derived(lines.years.flatMap((p) => [p.total, p.fixed]));
  const y = $derived(
    scaleLinear()
      .domain([Math.min(...values), Math.max(...values)])
      .nice(5)
      .range([height - bottom, top]),
  );
  const trace = (points: readonly Year[], line: "total" | "fixed") =>
    points.map((p) => `${x(p.year).toFixed(1)},${y(p[line]).toFixed(1)}`).join("L");
  const since = $derived(lines.years.filter(({ year }) => year >= BASE));

  /** The year under the pointer or the keyboard. */
  let at = $state.raw<Year>();
  const now = $derived(at ?? latest);
  const clear = () => (at = undefined);
  function point(e: PointerEvent & { readonly currentTarget: Element }) {
    const year = Math.round(x.invert(e.clientX - e.currentTarget.getBoundingClientRect().left));
    at = lines.years.find((p) => p.year === year);
  }
  function key(e: KeyboardEvent) {
    const i = lines.years.indexOf(now);
    const steps: Readonly<Record<string, number>> = {
      ArrowLeft: Math.max(0, i - 1),
      ArrowRight: i + 1,
      Home: 0,
      End: -1,
    };
    const to = steps[e.key];
    if (to === undefined) return;
    e.preventDefault();
    at = lines.years.at(to) ?? latest;
  }
</script>

<div bind:clientWidth={width} class="font-chart relative">
  <svg
    {width}
    {height}
    role="slider"
    aria-label="Year: women's share of all payroll jobs, and the same with the {BASE} industry mix"
    aria-valuemin={first.year}
    aria-valuemax={latest.year}
    aria-valuenow={now.year}
    aria-valuetext="{now.year}: {formatPercent(now.total)} of all jobs, {formatPercent(
      now.fixed,
    )} with the {BASE} mix"
    class="block touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    tabindex="0"
    onpointerdown={point}
    onpointermove={point}
    onpointercancel={clear}
    onpointerleave={(e) => {
      if (e.pointerType !== "touch") clear();
    }}
    onkeydown={key}
    onfocus={() => (at ??= latest)}
    onblur={clear}
  >
    <text x="0" y="12" class="axis-title">Women's share of jobs</text>
    <g class="tick">
      {#each y.ticks(5) as t (t)}
        <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text x={left - 6} y={y(t) + 4} text-anchor="end">{Math.round(t * 100)}%</text>
      {/each}
      <line x1={left} x2={xEnd} y1={height - bottom} y2={height - bottom} stroke={ink.axis} />
      {#each x.ticks(width >= 520 ? 6 : 3) as year (year)}
        <text x={x(year)} y={height - 8} text-anchor="middle">{year}</text>
      {/each}
    </g>

    <!-- Both lines are the same measure, solid and dashed, so only the gap between them is coloured. -->
    <path
      d="M{trace(since, 'total')}L{trace(since.toReversed(), 'fixed')}Z"
      fill={palette.categorical[1]}
    />
    <g fill="none" stroke={ink.primary} stroke-linejoin="round">
      <path d="M{trace(lines.years, 'fixed')}" stroke-width={2} stroke-dasharray="5 4" />
      <path d="M{trace(lines.years, 'total')}" stroke-width={2.5} />
    </g>
    <circle cx={x(BASE)} cy={y(base.total)} r={4} fill={ink.primary} />

    <g class="mark-label" fill={ink.primary} text-anchor="end">
      <text x={xEnd} y={y(latest.total) - 9} font-weight={600}>All payroll jobs</text>
      <text x={xEnd} y={y(latest.fixed) + 18}>With the {BASE} industry mix</text>
    </g>

    {#if at}
      {@const cx = x(at.year)}
      <line x1={cx} x2={cx} y1={top} y2={height - bottom} stroke={ink.primary} opacity={0.35} />
      <circle {cx} cy={y(at.total)} r={4} fill={ink.primary} />
      <circle {cx} cy={y(at.fixed)} r={4} fill={ink.primary} />
    {/if}
  </svg>

  {#if at}
    <Tip
      title={String(at.year)}
      facts={[
        { label: "All payroll jobs", value: formatPercent(at.total), strong: true },
        {
          label: `With the ${String(BASE)} industry mix`,
          value: formatPercent(at.fixed),
          strong: true,
        },
        { label: "Due to the mix", value: formatPoints(at.total - at.fixed, true) },
      ]}
      at={{ x: x(at.year), within: width, bottom: bottom + 8 }}
    />
  {/if}
</div>
