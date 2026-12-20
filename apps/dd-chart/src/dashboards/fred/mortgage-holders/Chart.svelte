<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatShare } from "../format";
  import Tip from "../Tip.svelte";
  import { BANDS, formatDollars, type Holdings, type Measure } from "./load";

  let { holdings, measure }: { holdings: Holdings; measure: Measure } = $props();

  let width = $state(0);
  const height = $derived(width < 560 ? 340 : 420);
  const pad = { top: 8, right: 12, bottom: 26, left: 44 };

  const quarters = $derived(holdings.quarters);
  const first = $derived(quarters[0]?.t ?? 0);
  const last = $derived(quarters.at(-1)?.t ?? 1);
  const x = $derived(
    scaleLinear()
      .domain([first, last])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, measure === "share" ? 1 : Math.max(...quarters.map((q) => q.total))])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );
  const yTicks = $derived(y.ticks(5));
  const xTicks = $derived(x.ticks(width < 560 ? 4 : 9));
  const tick = (v: number): string =>
    measure === "share"
      ? `${String(Math.round(v * 100))}%`
      : v === 0
        ? "0"
        : `$${String(v / 1e6)}tn`;

  // Each band's floor and ceiling at every quarter, in px: the running sum of the bands below it.
  const stack = $derived(
    BANDS.map((_, b) =>
      quarters.map((q) => {
        const scale = measure === "share" ? q.total : 1;
        const below = q.bands.slice(0, b).reduce((s, v) => s + v, 0) / scale;
        return { x: x(q.t), lo: y(below), hi: y(below + (q.bands[b] ?? 0) / scale) };
      }),
    ),
  );
  const area = (edge: readonly { x: number; lo: number; hi: number }[]): string =>
    `M${edge.map((p) => `${p.x.toFixed(1)},${p.hi.toFixed(1)}`).join("L")}L${edge
      .toReversed()
      .map((p) => `${p.x.toFixed(1)},${p.lo.toFixed(1)}`)
      .join("L")}Z`;

  // The quarter the pointer or keyboard is on; unset shows no crosshair.
  let at = $state<number>();
  const hovered = $derived(at === undefined ? undefined : quarters[at]);
  function nearest(px: number): number {
    const t = x.invert(px);
    let best = 0;
    for (let i = 1; i < quarters.length; i++)
      if (Math.abs((quarters[i]?.t ?? 0) - t) < Math.abs((quarters[best]?.t ?? 0) - t)) best = i;
    return best;
  }
  function onkeydown(e: KeyboardEvent) {
    const n = quarters.length - 1;
    const step = e.shiftKey ? 4 : 1;
    const now = at ?? n;
    const next =
      e.key === "ArrowLeft"
        ? Math.max(0, now - step)
        : e.key === "ArrowRight"
          ? Math.min(n, now + step)
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? n
              : undefined;
    if (next === undefined) return;
    e.preventDefault();
    at = next;
  }
  // What a screen reader hears at a quarter: its total and every holder's share, top band first.
  const valueText = $derived.by(() => {
    const q = hovered ?? quarters.at(-1);
    if (q === undefined) return "";
    const parts = BANDS.toReversed().map(
      (b) => `${b.label} ${formatShare(q.bands[BANDS.indexOf(b)] ?? 0, q.total)}`,
    );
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
      aria-valuemax={quarters.length - 1}
      aria-valuenow={at ?? quarters.length - 1}
      aria-valuetext={valueText}
      class="block touch-pan-y outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
      onpointermove={(e) => (at = nearest(e.offsetX))}
      onpointerleave={() => (at = undefined)}
      onblur={() => (at = undefined)}
      {onkeydown}
    >
      {#each yTicks as t (t)}
        {#if measure === "dollars"}
          <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        {/if}
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{tick(t)}</text>
      {/each}
      {#each BANDS as band, b (band.key)}
        <path d={area(stack[b] ?? [])} fill={band.fill} />
      {/each}
      {#each xTicks as t (t)}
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
    {@const others = BANDS.find((b) => b.key === "other")}
    <Tip x={x(hovered.t)} y={height / 2} {width} {height}>
      <p class="flex justify-between font-semibold">
        <span>End of {hovered.label}</span>
        <span class="tabular-nums">{formatDollars(hovered.total)}</span>
      </p>
      <ul class="mt-1 space-y-0.5">
        {#each BANDS.toReversed() as band (band.key)}
          {@const value = hovered.bands[BANDS.indexOf(band)] ?? 0}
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
          {#if band === others}
            {#each band.holders
              .map((h) => ({ h, v: hovered.holders.get(h.id) ?? 0 }))
              .filter((m) => m.v > 0)
              .toSorted((a, b) => b.v - a.v) as m (m.h.id)}
              <li class="flex gap-1.5 pl-[4.5rem] text-secondary">
                <span class="min-w-0 flex-1 truncate">{m.h.name}</span>
                <span class="shrink-0 tabular-nums">{formatDollars(m.v)}</span>
              </li>
            {/each}
          {/if}
        {/each}
      </ul>
    </Tip>
  {/if}
</div>
