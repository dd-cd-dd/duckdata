<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatShare } from "../format";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import { BANDS, formatDollars, SMALL, type Measure, type Quarter } from "./load";

  let { quarters, measure }: { quarters: readonly Quarter[]; measure: Measure } = $props();

  let width = $state(0);
  const narrow = $derived(width < 560);
  const height = $derived(narrow ? 360 : 440);
  const pad = { top: 30, right: 12, bottom: 26, left: 44 };

  const x = $derived(
    scaleLinear()
      .domain([quarters[0]?.t ?? 0, quarters.at(-1)?.t ?? 1])
      .range([pad.left, width - pad.right]),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, measure === "share" ? 1 : Math.max(...quarters.map((q) => q.total))])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );
  const tick = (v: number): string =>
    measure === "share"
      ? `${String(Math.round(v * 100))}%`
      : v === 0
        ? "0"
        : `$${String(v / 1e6)}tn`;

  // The line along the top of band `b`, left to right: the sum of it and the bands below it.
  const edge = (b: number): string[] =>
    quarters.map((q) => {
      const sum = q.bands.slice(b).reduce((s, v) => s + v, 0);
      return `${x(q.t).toFixed(1)},${y(measure === "share" ? sum / q.total : sum).toFixed(1)}`;
    });

  // The quarter the pointer or keyboard is on; unset shows no crosshair.
  let at = $state<number>();
  const hovered = $derived(at === undefined ? undefined : quarters[at]);
  const end = $derived(quarters.length - 1);
  function point(px: number) {
    const gaps = quarters.map((q) => Math.abs(q.t - x.invert(px)));
    at = gaps.indexOf(Math.min(...gaps));
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") at = undefined;
    const now = at ?? end;
    const step = e.shiftKey ? 4 : 1;
    const next = new Map([
      ["ArrowLeft", now - step],
      ["ArrowRight", now + step],
      ["Home", 0],
      ["End", end],
    ]).get(e.key);
    if (next === undefined) return;
    e.preventDefault();
    at = Math.max(0, Math.min(end, next));
  }
  // What a screen reader hears at a quarter: its total and every holder's share, top band first.
  const valueText = $derived.by(() => {
    const q = quarters[at ?? end];
    if (q === undefined) return "";
    const parts = BANDS.map((b, i) => `${b.label} ${formatShare(q.bands[i] ?? 0, q.total)}`);
    return `${q.label}: ${formatDollars(q.total)}; ${parts.join(", ")}`;
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Quarter: the left and right arrows step a quarter, with Shift a year"
      aria-valuemin={0}
      aria-valuemax={end}
      aria-valuenow={at ?? end}
      aria-valuetext={valueText}
      class="block touch-pan-y focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
      {onkeydown}
      {...pointing(point, () => (at = undefined))}
    >
      <text x="0" y="14" class="axis-title">
        {measure === "share" ? "Share of home mortgage debt" : "Home mortgage debt"}
      </text>
      {#each y.ticks(5) as t (t)}
        {#if measure === "dollars"}
          <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        {/if}
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{tick(t)}</text>
      {/each}
      {#each BANDS as band, b (band.label)}
        <path d="M{[...edge(b), ...edge(b + 1).toReversed()].join('L')}Z" fill={band.fill} />
      {/each}
      {#each x.ticks(narrow ? 4 : 9) as t (t)}
        <text x={x(t)} y={height - pad.bottom + 18} text-anchor="middle" class="tick">{t}</text>
      {/each}
      <line
        x1={pad.left}
        x2={width - pad.right}
        y1={height - pad.bottom}
        y2={height - pad.bottom}
        stroke={ink.axis}
      />
      {#if hovered}
        <line
          x1={x(hovered.t)}
          x2={x(hovered.t)}
          y1={pad.top}
          y2={height - pad.bottom}
          stroke={ink.primary}
          stroke-width="1"
        />
      {/if}
    </svg>
  {/if}
  {#if hovered}
    <Tip x={x(hovered.t)} y={height / 2} {width} {height}>
      <p class="flex justify-between font-semibold">
        <span>End of {hovered.label}</span>
        <span class="tabular-nums">{formatDollars(hovered.total)}</span>
      </p>
      <ul class="mt-1 space-y-0.5">
        {#each BANDS as band, b (band.label)}
          {@const value = hovered.bands[b] ?? 0}
          <li class="flex items-center gap-1.5">
            <span
              class="inline-block size-2.5 shrink-0 rounded-[2px]"
              style:background-color={band.fill}
            ></span>
            <span class="w-12 shrink-0 text-right font-semibold tabular-nums"
              >{formatShare(value, hovered.total)}</span
            >
            <span class="min-w-0 flex-1 text-secondary">{band.label}</span>
            <span class="shrink-0 text-secondary tabular-nums">{formatDollars(value)}</span>
          </li>
          <!-- On a phone these rows would hide the chart. -->
          {#if band.ids.length > 1 && !narrow}
            {#each [...SMALL]
              .map(([id, name]) => ({ name, value: hovered.holders.get(id) ?? 0 }))
              .filter((small) => small.value > 0)
              .toSorted((a, b) => b.value - a.value) as small (small.name)}
              <li class="flex gap-1.5 pl-[4.5rem] text-secondary">
                <span class="min-w-0 flex-1 truncate">{small.name}</span>
                <span class="shrink-0 tabular-nums">{formatDollars(small.value)}</span>
              </li>
            {/each}
          {/if}
        {/each}
      </ul>
    </Tip>
  {/if}
</div>
