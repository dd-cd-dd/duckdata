<script lang="ts">
  // Each month as a dot: the jobs change (x) against the index (y) over the same span. Months of the
  // 2020-21 swing beyond every other month's change sit past a break in the axis at that edge.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatJobsChange } from "../format";
  import Tip from "../Tip.svelte";
  import { HEIGHT, PERIODS, changeLabel, spanLabel, y, type Month, type Span } from "./model";

  let {
    months,
    span,
    hovered = $bindable(),
  }: { months: readonly Month[]; span: Span; hovered: number | undefined } = $props();

  let width = $state(0);
  const BAND = 34;
  const GAP = 10;
  const left = 30;
  const right = 8;
  const steady = $derived(months.filter((m) => m.period !== "pandemic").map((m) => m.change[span]));
  const pad = $derived((Math.max(...steady) - Math.min(...steady)) * 0.04);
  const lo = $derived(Math.min(...steady) - pad);
  const hi = $derived(Math.max(...steady) + pad);
  const below = $derived(months.some((m) => m.change[span] < lo));
  const beyond = $derived(months.some((m) => m.change[span] > hi));
  const x0 = $derived(left + (below ? BAND + GAP : 0));
  const x1 = $derived(Math.max(x0 + 1, width - right - (beyond ? BAND + GAP : 0)));
  const x = $derived(scaleLinear().domain([lo, hi]).range([x0, x1]));
  /** Where the off-scale bands beside the plot start; the gaps between are the axis's breaks. */
  const bands = $derived([...(below ? [left] : []), ...(beyond ? [x1 + GAP] : [])]);
  const px = (m: Month) => {
    const c = m.change[span];
    return c < lo ? left + BAND / 2 : c > hi ? x1 + GAP + BAND / 2 : x(c);
  };
  const at = $derived(months.find((m) => m.month === hovered));

  function point(e: MouseEvent) {
    hovered = undefined;
    let reach = 24 * 24;
    for (const m of months) {
      const d = (px(m) - e.offsetX) ** 2 + (y(m.index[span]) - e.offsetY) ** 2;
      if (d < reach) [hovered, reach] = [m.month, d];
    }
  }
</script>

<div
  class="font-chart relative"
  style:height="{HEIGHT}px"
  bind:clientWidth={width}
  role="presentation"
  onpointermove={point}
  onclick={point}
  onpointerleave={() => (hovered = undefined)}
>
  <svg {width} height={HEIGHT} class="block" aria-hidden="true">
    <g class="tick">
      {#each [0, 25, 50, 75, 100] as v (v)}
        {#each [[x0, x1], ...bands.map((from) => [from, from + BAND])] as [from, to] (from)}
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
      <line x1={x(0)} x2={x(0)} y1={y(100)} y2={y(0)} stroke={ink.secondary} />
      <!-- Clear of the bands' own labels. -->
      {#each x
        .ticks(width < 360 ? 3 : 5)
        .filter((t) => x(t) - x0 >= 22 && x1 - x(t) >= 22) as t (t)}
        <text x={x(t)} y={y(0) + 16} text-anchor="middle"
          >{formatJobsChange(t).replace(/\.0+(?=[KM])/, "")}</text
        >
      {/each}
      {#each bands as from (from)}
        <text x={from + BAND / 2} y={y(0) + 16} text-anchor="middle">off scale</text>
      {/each}
    </g>
    <text x={left + (width - left) / 2} y={HEIGHT - 4} text-anchor="middle" class="axis-title"
      >{changeLabel(span)}</text
    >
    {#each Object.entries(PERIODS) as [period, { paint }] (period)}
      {#each months.filter((m) => m.period === period) as m (m.month)}
        <circle
          cx={px(m)}
          cy={y(m.index[span])}
          r={period === "other" ? 3 : 3.5}
          fill={m.preliminary ? ink.hollow : paint}
          fill-opacity={period === "other" ? 0.45 : 1}
          stroke={m.preliminary ? ink.primary : period === "other" ? "none" : ink.surface}
          stroke-width={m.preliminary ? 1.25 : 0.75}
        />
      {/each}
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
    {@const corner = px(at) < x0 + 210 && y(at.index[span]) < y(100) + 90}
    <Tip
      title={at.name}
      facts={[
        { label: `${spanLabel(span)} index`, value: at.index[span].toFixed(1), strong: true },
        { label: changeLabel(span), value: formatJobsChange(at.change[span]), strong: true },
      ]}
      note={at.change[span] < lo || at.change[span] > hi
        ? "Off the scale: beyond every month outside 2020–21."
        : undefined}
      width={208}
      at={{
        within: width,
        ...(corner ? { x: width - right, bottom: HEIGHT - y(0) + 4 } : { x: x0, top: y(100) + 4 }),
      }}
    />
  {/if}
</div>
