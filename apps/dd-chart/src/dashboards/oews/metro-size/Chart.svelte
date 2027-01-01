<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import {
    formatChange,
    formatCount,
    formatDollars,
    formatJobs,
    formatK,
    formatTimes,
  } from "../format";
  import Tip from "../Tip.svelte";
  import { LEVELS, type Area, type Level, type Size } from "./load";

  let { size, pointed = $bindable("") }: { size: Size; pointed: string } = $props();

  let width = $state(0);
  const height = $derived(width < 640 ? 420 : 480);
  const pad = { top: 24, right: 104, bottom: 44, left: 46 } as const;
  /** Inside the field's sides, so the dot of the largest area is whole on it. */
  const INSET = 8;

  const x = $derived(
    scaleLog()
      .domain([
        Math.min(...size.areas.map((a) => a.jobs)),
        Math.max(...size.areas.map((a) => a.jobs)),
      ])
      .nice()
      .range([pad.left + INSET, Math.max(pad.left + INSET + 1, width - pad.right - INSET)]),
  );
  const y = $derived(
    scaleLog()
      .domain([
        Math.min(...size.areas.map((a) => a.p10)) * 0.95,
        Math.max(...size.areas.map((a) => a.p90)) * 1.15,
      ])
      .range([height - pad.bottom, pad.top]),
  );
  const yTicks = $derived(
    [25_000, 50_000, 100_000, 200_000, 400_000].filter((t) => y(t) >= pad.top),
  );

  // The largest area and the best paid, named on the chart.
  const named = $derived(
    new Set([
      ...size.areas.slice(0, 1),
      ...size.areas.toSorted((a, b) => b.p90 - a.p90).slice(0, 1),
    ]),
  );
  // The metros' dots go on top.
  const drawn = $derived(size.areas.toSorted((a, b) => Number(b.nonmetro) - Number(a.nonmetro)));
  const color = (a: Area, l: Level): string => (a.territory ? ink.mixed : l.color);

  /** The area whose nearest dot is under the pointer, within 24px. */
  function point(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    let best = { code: "", d: 24 };
    for (const a of size.areas)
      for (const l of LEVELS) {
        const d = Math.hypot(x(a.jobs) - e.clientX + box.left, y(a[l.id]) - e.clientY + box.top);
        if (d < best.d) best = { code: a.code, d };
      }
    pointed = best.code;
  }

  /** Keyboard: left and right step through the areas by size. */
  const bySize = $derived(size.areas.toReversed());
  const at = $derived(bySize.findIndex((a) => a.code === pointed));
  const active = $derived(bySize[at]);
  function key(e: KeyboardEvent) {
    const last = bySize.length - 1;
    const step = (to: number) => (pointed = bySize[Math.min(last, Math.max(0, to))]?.code ?? "");
    if (e.key === "ArrowRight" || e.key === "ArrowUp") step(at + 1);
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") step(at < 0 ? last : at - 1);
    else if (e.key === "Home") step(0);
    else if (e.key === "End") step(last);
    else if (e.key === "Escape") pointed = "";
    else return;
    e.preventDefault();
  }

  const TIP_WIDTH = 248;
</script>

<div
  class="font-chart relative outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Pay against size of the local labour market"
  aria-valuemin={0}
  aria-valuemax={bySize.length - 1}
  aria-valuenow={Math.max(0, at)}
  aria-valuetext={active === undefined
    ? "Areas; left and right step through them by size"
    : `${active.name}: ${formatCount(active.jobs)} jobs, 10th percentile ${formatDollars(active.p10)}, median ${formatDollars(active.median)}, 90th percentile ${formatDollars(active.p90)}`}
  onkeydown={key}
  onblur={() => (pointed = "")}
>
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block select-none"
      aria-hidden="true"
      onpointerdown={point}
      onpointermove={point}
      onpointerleave={(e) => {
        if (e.pointerType === "mouse") pointed = "";
      }}
    >
      <!-- The middle shades of the ramp are as light as a dark figure, so the plot is on white. -->
      <rect
        class="on-white"
        x={pad.left}
        y={pad.top}
        width={Math.max(0, width - pad.right - pad.left)}
        height={height - pad.bottom - pad.top}
        fill={ink.surface}
      />
      {#each yTicks as t (t)}
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatK(t)}</text
        >
        <line
          class="on-white"
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={ink.hairline}
        />
      {/each}
      {#each x.ticks(3) as t (t)}
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatJobs(t)}</text
        >
        <line
          class="on-white"
          x1={x(t)}
          x2={x(t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={ink.hairline}
        />
      {/each}
      <text x="0" y="12" class="axis-title">Annual pay (log scale)</text>
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Jobs in the area (log scale)</text
      >

      <g class="on-white" opacity={active === undefined ? 1 : 0.35}>
        {#each drawn as a (a.code)}
          {#each LEVELS as l (l.id)}
            <circle
              cx={x(a.jobs)}
              cy={y(a[l.id])}
              r="2.75"
              fill={a.nonmetro ? "none" : color(a, l)}
              stroke={a.nonmetro ? color(a, l) : ink.surface}
              stroke-width={a.nonmetro ? 1 : 0.5}
            />
          {/each}
        {/each}
      </g>

      {#each size.fits as f (f.id)}
        {@const [lo, hi] = size.span}
        {#each [{ stroke: ink.surface, w: 5 }, { stroke: f.color, w: 2 }] as { stroke, w } (w)}
          <line
            class="on-white"
            x1={x(lo)}
            x2={x(hi)}
            y1={y(f.pay(lo))}
            y2={y(f.pay(hi))}
            {stroke}
            stroke-width={w}
            stroke-linecap="round"
          />
        {/each}
        <text y={y(f.pay(hi))} class="mark-label fill-ink">
          <tspan x={width - pad.right + 6}>{f.label}</tspan>
          <tspan x={width - pad.right + 6} dy="1.2em" class="fill-secondary"
            >{formatChange(10 ** f.slope)} per 10× jobs</tspan
          >
        </text>
      {/each}

      <g class="on-white">
        {#each named as a (a.code)}
          {#if a !== active}
            <text
              x={x(a.jobs)}
              y={y(a.p90) - 7}
              text-anchor={x(a.jobs) > width - pad.right - 60 ? "end" : "middle"}
              class="mark-label fill-ink"
              stroke={ink.surface}
              stroke-width="3"
              paint-order="stroke">{a.name.split(/[-,]/)[0]}</text
            >
          {/if}
        {/each}

        {#if active !== undefined}
          {@const cx = x(active.jobs)}
          <line x1={cx} x2={cx} y1={y(active.p10)} y2={y(active.p90)} stroke={ink.primary} />
          {#each LEVELS as l (l.id)}
            <circle
              {cx}
              cy={y(active[l.id])}
              r="5"
              fill={active.nonmetro ? ink.surface : color(active, l)}
              stroke={active.nonmetro ? color(active, l) : ink.surface}
              stroke-width="2"
            />
          {/each}
        {/if}
      </g>
    </svg>

    {#if active !== undefined}
      {@const cx = x(active.jobs)}
      {@const right = cx + 14 + TIP_WIDTH <= width}
      <!-- Where neither side has room, as on a phone, it goes under the plot, clear of the dots. -->
      <Tip
        width={TIP_WIDTH}
        left={right ? cx + 14 : cx - 14 - TIP_WIDTH}
        top={right || cx >= 14 + TIP_WIDTH
          ? Math.min(height - 150, Math.max(0, y(active.p90) - 8))
          : height - pad.bottom + 4}
      >
        <p class="font-semibold">{active.name}</p>
        <p class="text-secondary">
          {active.territory
            ? "Territory: left out of the lines"
            : active.nonmetro
              ? "Non-metro area: a BLS grouping of rural counties"
              : "Metro area"}
        </p>
        <dl class="mt-1.5 grid grid-cols-[1fr_auto] gap-x-3 gap-y-0.5">
          <dt class="text-secondary">Jobs</dt>
          <dd class="text-right tabular-nums">{formatCount(active.jobs)}</dd>
          {#each LEVELS as l (l.id)}
            <dt class="inline-flex items-center gap-1.5 text-secondary">
              <span class="inline-block h-0.5 w-3" style:background-color={l.color}></span>{l.label}
            </dt>
            <dd class="text-right font-semibold tabular-nums">{formatDollars(active[l.id])}</dd>
          {/each}
          <dt class="text-secondary">90th ÷ 10th</dt>
          <dd class="text-right tabular-nums">{formatTimes(active.p90 / active.p10)}</dd>
        </dl>
      </Tip>
    {/if}
  {/if}
</div>
