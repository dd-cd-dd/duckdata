<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatShare, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { BANDS, formatDollars, type Holdings, type Measure } from "./load";

  let { holdings, measure }: { holdings: Holdings; measure: Measure } = $props();

  let width = $state(0);
  const height = $derived(width < 560 ? 340 : 420);
  const pad = { top: 8, right: 12, bottom: 26, left: 44 };
  const LABEL = { size: 12, height: 16 };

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
  const xTicks = $derived(
    x.ticks(width < 560 ? 4 : 9).filter((t) => Number.isInteger(t) && t % 5 === 0),
  );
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
  const ceiling = (edge: readonly { x: number; hi: number }[]): string =>
    `M${edge.map((p) => `${p.x.toFixed(1)},${p.hi.toFixed(1)}`).join("L")}`;

  // A band's name sits inside it where its whole box clears the band's edges by the most;
  // a band never that thick goes unlabelled (the legend and the tooltip name it).
  const labels = $derived(
    BANDS.flatMap((band, b) => {
      const edge = stack[b] ?? [];
      const w = Math.max(...band.lines.map((l) => textWidth(l, `600 ${String(LABEL.size)}px`))) + 8;
      const h = band.lines.length * LABEL.height;
      let best = { margin: 2, x: 0, y: 0 };
      for (const p of edge) {
        const [left, right] = [p.x - w / 2, p.x + w / 2];
        if (left < pad.left || right > width - pad.right) continue;
        // The box's room is the lowest ceiling and highest floor anywhere under it.
        const span = edge.filter((e) => e.x >= left && e.x <= right);
        const top = Math.max(...span.map((e) => e.hi));
        const bottom = Math.min(...span.map((e) => e.lo));
        const [margin, cy] = [(bottom - top - h) / 2, (top + bottom) / 2];
        if (margin > best.margin) best = { margin, x: p.x, y: cy - h / 2 + LABEL.height / 2 };
      }
      return best.x === 0 ? [] : [{ band, x: best.x, y: best.y }];
    }),
  );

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
        <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={ink.hairline} />
        <text
          x={pad.left - 6}
          y={y(t)}
          dy="0.32em"
          text-anchor="end"
          class="fill-secondary text-[11px] tabular-nums">{tick(t)}</text
        >
      {/each}
      {#each BANDS as band, b (band.key)}
        <path d={area(stack[b] ?? [])} fill={band.fill} />
      {/each}
      <!-- A thin black edge between bands: each band's ceiling, over the fills. -->
      {#each BANDS.slice(0, -1) as band, b (band.key)}
        <path
          d={ceiling(stack[b] ?? [])}
          fill="none"
          stroke={ink.primary}
          stroke-width="0.75"
          stroke-linejoin="round"
        />
      {/each}
      {#each labels as label (label.band.key)}
        <text
          x={label.x}
          y={label.y}
          text-anchor="middle"
          fill={label.band.key === "other" ? ink.light : palette.marker_color}
          class="pointer-events-none text-[12px] font-semibold"
          >{#each label.band.lines as line, i (i)}<tspan
              x={label.x}
              dy={i === 0 ? "0.35em" : `${String(LABEL.height)}px`}>{line}</tspan
            >{/each}</text
        >
      {/each}
      {#each xTicks as t (t)}
        <text
          x={x(t)}
          y={height - pad.bottom + 16}
          text-anchor="middle"
          class="fill-secondary text-[11px] tabular-nums">{t}</text
        >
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
              class="inline-block size-2.5 shrink-0 rounded-[2px] border border-ink"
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
              <li class="flex gap-1.5 pl-[4.5rem] text-[11px] text-secondary">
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
