<script lang="ts">
  // Each month as a dot: the jobs change (x) against the index (y) over the same span. Months of the
  // 2020-21 swing beyond every other month's change sit past a break in the axis at that edge.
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
  const BAND = 34;
  const GAP = 10;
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
  /** The plot and the off-scale bands beside it, as stretches of the x axis: the gaps are its breaks. */
  const stretches = $derived<(readonly [number, number])[]>([
    ...(below.length > 0 ? [[left, left + BAND] as const] : []),
    [x0, x1],
    ...(beyond.length > 0 ? [[x1 + GAP, width - right] as const] : []),
  ]);
  // Ticks clear of the off-scale bands' own labels; on a phone every second one, counted from 0.
  const ticks = $derived.by(() => {
    const all = x.ticks(5);
    const step = ((all[1] ?? 1) - (all[0] ?? 0)) * (width < 360 ? 2 : 1);
    return all.filter((t) => Math.abs(t % step) < step / 4 && x(t) - x0 >= 22 && x1 - x(t) >= 22);
  });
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
    <g class="tick">
      {#each [0, 25, 50, 75, 100] as v (v)}
        {#each stretches as [from, to] (from)}
          <line
            x1={from}
            x2={to}
            y1={y(v)}
            y2={y(v)}
            stroke={v === 50 ? ink.secondary : ink.hairline}
          />
        {/each}
        <text x={left - 6} y={y(v)} dy="0.32em" text-anchor="end">{v}</text>
      {/each}
      {#each ticks as t (t)}
        {#if t === 0}
          <line x1={x(t)} x2={x(t)} y1={top} y2={height - bottom} stroke={ink.secondary} />
        {/if}
        <text x={x(t)} y={height - bottom + 16} text-anchor="middle"
          >{formatJobsChange(t).replace(/\.0+(?=[KM])/, "")}</text
        >
      {/each}
      {#each [{ at: left, set: below }, { at: x1 + GAP, set: beyond }].filter((b) => b.set.length > 0) as band (band.at)}
        <text x={band.at + BAND / 2} y={height - bottom + 16} text-anchor="middle">off scale</text>
      {/each}
    </g>
    <text x={left + (width - left) / 2} y={height - 4} text-anchor="middle" class="axis-title"
      >{noun.charAt(0).toUpperCase() + noun.slice(1)} added a month</text
    >
    {#each drawn as m (m.month)}
      {@const paint = PAINT[m.period]}
      <circle
        cx={px(m)}
        cy={y(m.index[span])}
        r={m.period === "other" ? 3 : 3.5}
        fill={m.preliminary ? ink.hollow : paint}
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
      width={208}
      at={{
        within: width,
        ...(corner ? { x: width - right, bottom: bottom + 4 } : { x: x0, top: top + 4 }),
      }}
    />
  {/if}
</div>
