<script lang="ts">
  // The index month by month: one line coloured by period, a rule at 50, a crosshair that snaps to
  // the nearest month and is shared with the scatter through `hovered`.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatJobsChange } from "../format";
  import Tip from "../Tip.svelte";
  import {
    HEIGHT,
    PERIODS,
    SPANS,
    changeLabel,
    spanLabel,
    y,
    type Month,
    type Span,
  } from "./model";

  let {
    months,
    span,
    hovered = $bindable(),
  }: { months: readonly Month[]; span: Span; hovered: number | undefined } = $props();

  let width = $state(0);
  const left = 30;
  const right = 8;
  const first = $derived(months[0]?.month ?? 0);
  const last = $derived(months.at(-1)?.month ?? 0);
  // In years, so the ticks fall on them.
  const x = $derived(
    scaleLinear()
      .domain([first / 12, last / 12])
      .range([left, Math.max(left + 1, width - right)]),
  );
  // One path for each run of a period, the preliminary months a run of their own; each starts at the
  // last run's final month, so the line is unbroken.
  const runs = $derived.by(() => {
    const out: { start: Month; d: string }[] = [];
    let from = "";
    for (const m of months) {
      const point = `${x(m.month / 12).toFixed(1)},${y(m.index[span]).toFixed(1)}`;
      const run = out.at(-1);
      if (run?.start.period === m.period && run.start.preliminary === m.preliminary)
        run.d += `L${point}`;
      else out.push({ start: m, d: `M${from}${point}` });
      from = `${point}L`;
    }
    return out;
  });
  const at = $derived(months.find((m) => m.month === hovered));

  function choose(month: number) {
    hovered = Math.max(first, Math.min(last, month));
  }
  const point = (e: MouseEvent) => {
    choose(Math.round(x.invert(e.offsetX) * 12));
  };
  function onkeydown(e: KeyboardEvent) {
    const from = hovered ?? last + 1;
    const to = {
      ArrowLeft: from - 1,
      ArrowDown: from - 1,
      ArrowRight: from + 1,
      ArrowUp: from + 1,
      PageDown: from - 12,
      PageUp: from + 12,
      Home: first,
      End: last,
    }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    choose(to);
  }
</script>

<!-- A tap sends no pointermove, only a click, which comes after the leave and blur that clear. -->
<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{HEIGHT}px"
  bind:clientWidth={width}
  role="slider"
  tabindex="0"
  aria-label="Month"
  aria-valuemin={first}
  aria-valuemax={last}
  aria-valuenow={hovered ?? last}
  aria-valuetext={at
    ? `${at.name}: ${spanLabel(span)} index ${at.index[span].toFixed(1)}`
    : "No month chosen"}
  onpointermove={point}
  onclick={point}
  onpointerleave={() => (hovered = undefined)}
  {onkeydown}
  onblur={() => (hovered = undefined)}
>
  <svg {width} height={HEIGHT} class="block" aria-hidden="true">
    <g class="tick">
      {#each [0, 25, 50, 75, 100] as v (v)}
        <line
          x1={left}
          x2={width - right}
          y1={y(v)}
          y2={y(v)}
          stroke={v === 50 ? ink.secondary : ink.hairline}
        />
        <text x={left - 6} y={y(v)} dy="0.32em" text-anchor="end">{v}</text>
      {/each}
      {#each x.ticks(4) as year (year)}
        <line x1={x(year)} x2={x(year)} y1={y(0)} y2={y(0) + 4} stroke={ink.axis} />
        <text x={x(year)} y={y(0) + 16} text-anchor="middle">{year}</text>
      {/each}
    </g>
    {#each runs as { start, d } (start.month)}
      <path
        {d}
        fill="none"
        stroke={PERIODS[start.period].paint}
        stroke-width={start.period === "other" ? 1.25 : 1.75}
        stroke-linejoin="round"
        stroke-dasharray={start.preliminary ? "3 2" : undefined}
      />
    {/each}
    {#if at}
      {@const cx = x(at.month / 12)}
      <line x1={cx} x2={cx} y1={y(100)} y2={y(0)} stroke={ink.primary} />
      <circle
        {cx}
        cy={y(at.index[span])}
        r={4.5}
        fill={at.preliminary ? ink.hollow : PERIODS[at.period].paint}
        stroke={at.preliminary ? ink.primary : "none"}
      />
    {/if}
  </svg>
  {#if at}
    <Tip
      title={at.name}
      facts={[
        ...SPANS.map((s) => ({
          label: `${spanLabel(s)} index`,
          value: at.index[s].toFixed(1),
          strong: s === span,
        })),
        { label: changeLabel(span), value: formatJobsChange(at.change[span]), strong: true },
      ]}
      width={208}
      at={{ x: x(at.month / 12), within: width, top: 4 }}
    />
  {/if}
</div>
