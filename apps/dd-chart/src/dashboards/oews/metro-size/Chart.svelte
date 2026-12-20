<script lang="ts">
  import { scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCount, formatDollars, formatJobs, formatK, formatTimes } from "../format";
  import Tip from "../Tip.svelte";
  import { LEVELS, firstCity, fitted, type Area, type Size } from "./load";

  let { size, pointed = $bindable("") }: { size: Size; pointed: string } = $props();

  /** Areas named on the chart, by code: the largest and the best paid. */
  const NAMED: readonly string[] = ["35620", "41940"];

  let width = $state(0);
  const narrow = $derived(width < 640);
  const height = $derived(narrow ? 420 : 480);
  const pad = { top: 24, right: 94, bottom: 44, left: 46 } as const;

  const x = $derived(
    scaleLog()
      .domain([10_000, 10_000_000])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const y = $derived(
    scaleLog()
      .domain([20_000, 240_000])
      .range([height - pad.bottom, pad.top]),
  );
  const X_TICKS = [10_000, 100_000, 1_000_000, 10_000_000];
  const Y_TICKS = [25_000, 50_000, 100_000, 200_000];

  // Non-metro areas and territories underneath, the metros on top; every area three times.
  const layers = $derived(
    (["nonmetro", "territory", "metro"] as const).map((kind) =>
      size.areas.filter((a) => a.kind === kind),
    ),
  );
  const color = (a: Area, i: number): string =>
    a.kind === "metro" ? (LEVELS[i]?.color ?? ink.mixed) : ink.mixed;

  const active = $derived(size.areas.find((a) => a.code === pointed));

  /** The area whose nearest dot is under the pointer, within 24px. */
  function point(e: PointerEvent) {
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: { readonly code: string; readonly d: number } = { code: "", d: 24 * 24 };
    for (const a of size.areas) {
      const dx = (x(a.jobs) - px) ** 2;
      for (const l of LEVELS) {
        const d = dx + (y(a[l.id]) - py) ** 2;
        if (d < best.d) best = { code: a.code, d };
      }
    }
    pointed = best.code;
  }

  /** Keyboard: left and right step through the areas by size. */
  const bySize = $derived(size.areas.toReversed());
  const at = $derived(bySize.findIndex((a) => a.code === pointed));
  function key(e: KeyboardEvent) {
    const last = bySize.length - 1;
    const step = (to: number) => (pointed = bySize[Math.min(last, Math.max(0, to))]?.code ?? "");
    if (e.key === "ArrowRight" || e.key === "ArrowUp") step(at < 0 ? 0 : at + 1);
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") step(at < 0 ? last : at - 1);
    else if (e.key === "Home") step(0);
    else if (e.key === "End") step(last);
    else if (e.key === "Escape") pointed = "";
    else return;
    e.preventDefault();
  }

  const kindNote = (a: Area): string =>
    a.kind === "metro"
      ? "Metro area"
      : a.kind === "nonmetro"
        ? "Non-metro area: a BLS grouping of rural counties"
        : "Territory: left out of the lines";
  const valueText = $derived(
    active === undefined
      ? "Areas; left and right step through them by size"
      : `${active.name}: ${formatCount(active.jobs)} jobs, 10th percentile ${formatDollars(active.p10)}, median ${formatDollars(active.median)}, 90th percentile ${formatDollars(active.p90)}`,
  );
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
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (pointed = "")}
>
  {#if width > 0}
    <svg
      {width}
      {height}
      class="block select-none"
      aria-hidden="true"
      onpointermove={point}
      onpointerleave={() => (pointed = "")}
    >
      {#each Y_TICKS as t (t)}
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatK(t)}</text
        >
      {/each}
      {#each X_TICKS as t (t)}
        <text x={x(t)} y={height - pad.bottom + 16} text-anchor="middle" class="tick"
          >{formatJobs(t)}</text
        >
      {/each}
      <text x="0" y="12" class="axis-title">Annual pay</text>
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 5}
        text-anchor="middle"
        class="axis-title">Jobs in the area</text
      >
      {#each size.fits as f, i (f.level)}
        <text
          x={width - pad.right + 6}
          y={y(fitted(f, size.span[1]))}
          dy="0.32em"
          class="mark-label fill-ink">{LEVELS[i]?.label ?? ""}</text
        >
      {/each}

      <g>
        {#each Y_TICKS as t (t)}
          <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        {/each}
        {#each X_TICKS as t (t)}
          <line x1={x(t)} x2={x(t)} y1={pad.top} y2={height - pad.bottom} stroke={ink.hairline} />
        {/each}

        <g opacity={active === undefined ? 1 : 0.35}>
          {#each layers as areas, k (k)}
            {#each areas as a (a.code)}
              {#each LEVELS as l, i (l.id)}
                {#if a.kind === "nonmetro"}
                  <circle cx={x(a.jobs)} cy={y(a[l.id])} r="2.5" fill="none" stroke={color(a, i)} />
                {:else}
                  <circle
                    cx={x(a.jobs)}
                    cy={y(a[l.id])}
                    r="2.75"
                    fill={color(a, i)}
                    stroke={ink.surface}
                    stroke-width="0.5"
                  />
                {/if}
              {/each}
            {/each}
          {/each}
        </g>

        {#each size.fits as f, i (f.level)}
          {@const [lo, hi] = size.span}
          {@const c = LEVELS[i]?.color ?? ink.mixed}
          <line
            x1={x(lo)}
            x2={x(hi)}
            y1={y(fitted(f, lo))}
            y2={y(fitted(f, hi))}
            stroke={ink.surface}
            stroke-width="5"
            stroke-linecap="round"
          />
          <line
            x1={x(lo)}
            x2={x(hi)}
            y1={y(fitted(f, lo))}
            y2={y(fitted(f, hi))}
            stroke={c}
            stroke-width="2"
            stroke-linecap="round"
          />
        {/each}

        {#each NAMED as code (code)}
          {@const a = size.areas.find((b) => b.code === code)}
          {#if a !== undefined && a !== active}
            <text
              x={x(a.jobs)}
              y={y(a.p90) - 7}
              text-anchor={x(a.jobs) > width - pad.right - 60 ? "end" : "middle"}
              class="mark-label fill-ink"
              stroke={ink.surface}
              stroke-width="3"
              paint-order="stroke">{firstCity(a.name)}</text
            >
          {/if}
        {/each}

        {#if active !== undefined}
          {@const cx = x(active.jobs)}
          <line x1={cx} x2={cx} y1={y(active.p10)} y2={y(active.p90)} stroke={ink.primary} />
          {#each LEVELS as l, i (l.id)}
            <circle
              {cx}
              cy={y(active[l.id])}
              r="5"
              fill={active.kind === "nonmetro" ? ink.surface : color(active, i)}
              stroke={active.kind === "nonmetro" ? ink.mixed : ink.surface}
              stroke-width="2"
            />
          {/each}
        {/if}
      </g>
    </svg>

    {#if active !== undefined}
      {@const cx = x(active.jobs)}
      {@const left = cx + 14 + TIP_WIDTH > width ? cx - 14 - TIP_WIDTH : cx + 14}
      <Tip
        width={TIP_WIDTH}
        left={Math.max(0, left)}
        top={Math.min(height - 150, Math.max(0, y(active.p90) - 8))}
      >
        <p class="font-semibold">{active.name}</p>
        <p class="text-secondary">{kindNote(active)}</p>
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
