<script lang="ts">
  // The index month by month: one line coloured by period, a rule at 50, a crosshair that snaps to
  // the nearest month and is shared with the scatter through `hovered`.
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatJobsChange, formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { PAINT, PLOT, SPANS, spanLabel, type Month, type Span } from "./model";

  let {
    months,
    span,
    hovered = $bindable(),
  }: { months: readonly Month[]; span: Span; hovered: number | undefined } = $props();

  let width = $state(0);
  const { top, bottom, height } = PLOT;
  const left = 30;
  const right = 8;
  const first = $derived(months[0]);
  const last = $derived(months.at(-1));
  const x = $derived(
    scaleLinear()
      .domain([first?.year ?? 1991, (last?.year ?? 2026) + 1])
      .range([left, Math.max(left + 1, width - right)]),
  );
  const y = scaleLinear()
    .domain([0, 100])
    .range([height - bottom, top]);
  const years = $derived(
    x.ticks(width < 520 ? 4 : 8).filter((t) => Number.isInteger(t) && t >= (first?.year ?? 0)),
  );
  const point = (m: Month) => `${x(m.t).toFixed(1)},${y(m.index[span]).toFixed(1)}`;
  // One path per run of a period, each starting at the run before's last month so the line is
  // unbroken; the preliminary months follow as a dashed tail.
  const runs = $derived.by(() => {
    const out: { period: Month["period"]; d: string }[] = [];
    let run: Month[] = [];
    const final = months.filter((m) => !m.preliminary);
    for (const [i, m] of final.entries()) {
      const prev = final[i - 1];
      if (prev && prev.period !== m.period) {
        out.push({ period: prev.period, d: `M${run.map(point).join("L")}` });
        run = [prev];
      }
      run.push(m);
    }
    const end = run[0];
    if (end)
      out.push({ period: run.at(-1)?.period ?? end.period, d: `M${run.map(point).join("L")}` });
    return out;
  });
  const tail = $derived.by(() => {
    const start = months.findIndex((m) => m.preliminary);
    return start <= 0
      ? ""
      : `M${months
          .slice(start - 1)
          .map(point)
          .join("L")}`;
  });
  const at = $derived(months.find((m) => m.month === hovered));

  function nearest(px: number): Month | undefined {
    const t = x.invert(px);
    let best: Month | undefined;
    for (const m of months) if (!best || Math.abs(m.t - t) < Math.abs(best.t - t)) best = m;
    return best;
  }
  function onkeydown(e: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -12, PageDown: 12 }[e.key];
    if (step === undefined && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const i = months.findIndex((m) => m.month === hovered);
    const next =
      e.key === "Home"
        ? 0
        : e.key === "End"
          ? months.length - 1
          : Math.min(months.length - 1, Math.max(0, (i < 0 ? months.length : i) + (step ?? 0)));
    hovered = months[next]?.month;
  }
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  role="slider"
  tabindex="0"
  aria-label="Month"
  aria-valuemin={0}
  aria-valuemax={months.length - 1}
  aria-valuenow={Math.max(
    0,
    months.findIndex((m) => m.month === hovered),
  )}
  aria-valuetext={at
    ? `${formatMonth(at.month)}: ${spanLabel(span)} index ${at.index[span].toFixed(1)}`
    : "No month chosen"}
  onpointermove={(e) => (hovered = nearest(e.offsetX)?.month)}
  onpointerleave={() => (hovered = undefined)}
  {onkeydown}
  onblur={() => (hovered = undefined)}
>
  <svg {width} {height} class="block" aria-hidden="true">
    <g font-size={11} fill={ink.secondary} class="tabular-nums">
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
      {#each years as yr (yr)}
        <line
          x1={x(yr)}
          x2={x(yr)}
          y1={height - bottom}
          y2={height - bottom + 4}
          stroke={ink.axis}
        />
        <text x={x(yr)} y={height - bottom + 16} text-anchor="middle">{yr}</text>
      {/each}
    </g>
    <!-- The coloured periods are edged in ink, as light blue and green are faint on the page. -->
    {#each runs as run, i (i)}
      {#if run.period !== "other"}
        <path
          d={run.d}
          fill="none"
          stroke={ink.primary}
          stroke-width={3.25}
          stroke-linejoin="round"
        />
      {/if}
      <path
        d={run.d}
        fill="none"
        stroke={PAINT[run.period]}
        stroke-width={run.period === "other" ? 1.25 : 1.75}
        stroke-linejoin="round"
      />
    {/each}
    {#if tail !== ""}
      <path d={tail} fill="none" stroke={ink.primary} stroke-width={3.25} stroke-dasharray="3 2" />
      <path d={tail} fill="none" stroke={PAINT.recent} stroke-width={1.75} stroke-dasharray="3 2" />
    {/if}
    {#if at}
      <line x1={x(at.t)} x2={x(at.t)} y1={top} y2={height - bottom} stroke={ink.primary} />
      <circle
        cx={x(at.t)}
        cy={y(at.index[span])}
        r={4.5}
        fill={at.preliminary ? ink.light : PAINT[at.period]}
        stroke={ink.primary}
      />
    {/if}
  </svg>
  {#if at}
    {@const flip = x(at.t) > width / 2}
    <Tip
      title="{formatMonth(at.month)}{at.preliminary ? ' (preliminary)' : ''}"
      facts={[
        ...SPANS.map((s) => ({
          label: `${spanLabel(s)} index`,
          value: at.index[s].toFixed(1),
          strong: s === span,
        })),
        {
          label: `Jobs a month${span === 1 ? "" : `, ${String(span)}-month average`}`,
          value: formatJobsChange(at.change[span]),
        },
      ]}
      width="w-52"
      at={flip ? { top: 4, right: width - x(at.t) + 10 } : { top: 4, left: x(at.t) + 10 }}
    />
  {/if}
</div>
