<script lang="ts">
  // Each month as a dot: the jobs change (x) against the index (y) over the same span. Months of the
  // 2020-21 swing beyond every other month's change sit in an off-scale band at that edge.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatJobsChange, formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { PAINT, PLOT, spanLabel, type Month, type Scale, type Span } from "./model";

  let {
    months,
    span,
    scale,
    noun,
    hovered = $bindable(),
  }: {
    months: readonly Month[];
    span: Span;
    scale: Scale;
    /** What the jobs are: "private jobs", "manufacturing jobs". */
    noun: string;
    hovered: number | undefined;
  } = $props();

  let width = $state(0);
  const { top, bottom, height } = PLOT;
  const BAND = 30;
  const GAP = 6;
  const left = 30;
  const right = 8;
  const below = $derived(months.filter((m) => m.change[span] < scale.lo));
  const beyond = $derived(months.filter((m) => m.change[span] > scale.hi));
  const x0 = $derived(left + (below.length > 0 ? BAND + GAP : 0));
  const x1 = $derived(Math.max(x0 + 1, width - right - (beyond.length > 0 ? BAND + GAP : 0)));
  const x = $derived(scaleLinear().domain([scale.lo, scale.hi]).range([x0, x1]));
  const y = scaleLinear()
    .domain([0, 100])
    .range([height - bottom, top]);
  // Ticks clear of the off-scale bands, whose own label is the farthest change in them.
  const ticks = $derived(
    x.ticks(width < 360 ? 3 : 5).filter((t) => x(t) - x0 >= 26 && x1 - x(t) >= 26),
  );
  const px = (m: Month) => {
    const c = m.change[span];
    return c < scale.lo ? left + BAND / 2 : c > scale.hi ? x1 + GAP + BAND / 2 : x(c);
  };
  // Grey first, so the coloured periods are drawn over the crowd.
  const order: Record<Month["period"], number> = { other: 0, pandemic: 1, recent: 2 };
  const drawn = $derived(months.toSorted((a, b) => order[a.period] - order[b.period]));
  const at = $derived(months.find((m) => m.month === hovered));

  function nearest(e: PointerEvent): number | undefined {
    let best: number | undefined;
    let d = 24 * 24;
    for (const m of months) {
      const dd = (px(m) - e.offsetX) ** 2 + (y(m.index[span]) - e.offsetY) ** 2;
      if (dd < d) [best, d] = [m.month, dd];
    }
    return best;
  }
</script>

<div
  class="font-chart relative"
  style:height="{height}px"
  bind:clientWidth={width}
  role="presentation"
  onpointermove={(e) => (hovered = nearest(e))}
  onpointerleave={() => (hovered = undefined)}
>
  <svg {width} {height} class="block" aria-hidden="true">
    <g font-size={11} fill={ink.secondary} class="tabular-nums">
      {#if x0 < x(0) && x(0) < x1}
        <!-- Jobs rose, yet fewer than half of industries added: the quadrant the question is about. -->
        <rect x={x(0)} y={y(50)} width={x1 - x(0)} height={y(0) - y(50)} fill={ink.track} />
      {/if}
      {#each [0, 25, 50, 75, 100] as v (v)}
        <line
          x1={left}
          x2={width - right}
          y1={y(v)}
          y2={y(v)}
          stroke={v === 50 ? ink.secondary : ink.hairline}
          stroke-dasharray={v === 50 ? "4 3" : undefined}
        />
        <text x={left - 6} y={y(v)} dy="0.32em" text-anchor="end">{v}</text>
      {/each}
      {#each ticks as t (t)}
        {#if t === 0}
          <line x1={x(t)} x2={x(t)} y1={top} y2={height - bottom} stroke={ink.secondary} />
        {/if}
        <text x={x(t)} y={height - bottom + 16} text-anchor="middle">{formatJobsChange(t)}</text>
      {/each}
      <!-- Each band is labelled with the farthest change in it, so the reader sees how far off. -->
      {#each [{ at: left, set: below }, { at: x1 + GAP, set: beyond }].filter((b) => b.set.length > 0) as band (band.at)}
        {@const far = band.set
          .map((m) => m.change[span])
          .reduce((a, b) => (Math.abs(b) > Math.abs(a) ? b : a))}
        <rect x={band.at} y={top} width={BAND} height={height - top - bottom} fill={ink.track} />
        <text x={band.at + BAND / 2} y={height - bottom + 16} text-anchor="middle" font-size={10}
          >{formatJobsChange(far)}</text
        >
      {/each}
    </g>
    {#each drawn as m (m.month)}
      {@const paint = PAINT[m.period]}
      <circle
        cx={px(m)}
        cy={y(m.index[span])}
        r={m.period === "other" ? 3 : 3.5}
        fill={m.preliminary ? ink.light : paint}
        fill-opacity={m.period === "other" && !m.preliminary ? 0.45 : 1}
        stroke={m.preliminary ? ink.primary : m.period === "other" ? "none" : ink.surface}
        stroke-width={m.preliminary ? 1.25 : 0.75}
      />
    {/each}
    {#if at}
      <circle
        cx={px(at)}
        cy={y(at.index[span])}
        r={6.5}
        fill="none"
        stroke={ink.primary}
        stroke-width={1.5}
      />
    {/if}
  </svg>
  {#if at}
    <!-- In the top-left corner (jobs down, most industries adding), which few months reach; in
         the bottom-right one when the month itself is up there. -->
    {@const corner = px(at) < x0 + 210 && y(at.index[span]) < top + 90}
    <Tip
      title="{formatMonth(at.month)}{at.preliminary ? ' (preliminary)' : ''}"
      facts={[
        { label: `${spanLabel(span)} index`, value: at.index[span].toFixed(1), strong: true },
        {
          label: `${noun} a month${span === 1 ? "" : `, ${String(span)}-month average`}`,
          value: formatJobsChange(at.change[span]),
          strong: true,
        },
      ]}
      note={at.change[span] < scale.lo || at.change[span] > scale.hi
        ? "Off the scale: beyond every month outside 2020–21."
        : undefined}
      width="w-52"
      at={corner ? { bottom: bottom + 4, right: right + 4 } : { top: top + 4, left: x0 + 6 }}
    />
  {/if}
</div>
