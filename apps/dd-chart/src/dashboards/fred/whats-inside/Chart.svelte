<script lang="ts">
  import { ink, palette } from "../../../palette";
  import { formatCount, formatShare, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { MEASURES, type Band, type Inside } from "./load";

  let { inside }: { inside: Inside } = $props();

  let width = $state(0);
  const LABEL = 22;
  const BAR = 34;
  const RIBBON = 44;
  const height = MEASURES.length * (LABEL + BAR) + (MEASURES.length - 1) * RIBBON;
  const barTop = (i: number): number => i * (LABEL + BAR + RIBBON) + LABEL;

  /** `s` whole, or cut to fit `room` px with an ellipsis, or "" if under ten letters would show. */
  function fit(s: string, room: number): string {
    if (textWidth(s) <= room) return s;
    for (let n = s.length - 1; n >= 10; n--) {
      const cut = `${s.slice(0, n).trimEnd()}…`;
      if (textWidth(cut) <= room) return cut;
    }
    return "";
  }

  interface Segment {
    readonly band: Band;
    readonly x0: number;
    readonly x1: number;
    readonly share: number;
    /** The name inside, cut with an ellipsis to fit, or "" when too little of it fits. */
    readonly name: string;
    /** The share under the name, or "" when it does not fit. */
    readonly pct: string;
  }

  // Each bar lays the bands end to end at their share of the measure's total; a 2px gap of ground
  // parts neighbours, so a segment draws from x0 to x1 - 2.
  const bars = $derived(
    MEASURES.map((m, i) => {
      const total = inside.totals[m.id];
      let at = 0;
      const segments = inside.bands.map((band): Segment => {
        const share = total > 0 ? band.counts[m.id] / total : 0;
        const x0 = at * width;
        at += share;
        const x1 = at * width;
        const pct = formatShare(band.counts[m.id], total);
        const room = x1 - x0 - 2 - 8;
        return {
          band,
          x0,
          x1,
          share,
          name: fit(band.short, room),
          pct: textWidth(pct) <= room ? pct : "",
        };
      });
      return { m, i, top: barTop(i), total, segments };
    }),
  );

  function ribbon(a: Segment, b: Segment, y0: number, y1: number): string {
    const ym = (y0 + y1) / 2;
    const [a0, a1, b0, b1] = [a.x0, Math.max(a.x0, a.x1 - 2), b.x0, Math.max(b.x0, b.x1 - 2)];
    return `M${String(a0)},${String(y0)}L${String(a1)},${String(y0)}C${String(a1)},${String(ym)} ${String(b1)},${String(ym)} ${String(b1)},${String(y1)}L${String(b0)},${String(y1)}C${String(b0)},${String(ym)} ${String(a0)},${String(ym)} ${String(a0)},${String(y0)}Z`;
  }

  // What the pointer or keyboard is on: a band, with where to put its tooltip.
  let at = $state<{ readonly band: number; readonly x: number; readonly y: number }>();
  const band = $derived(at === undefined ? undefined : inside.bands[at.band]);
  /** The band a legend entry is pointed at or focused on: lit like a hovered one, no tooltip. */
  let lit = $state<number>();
  const on = $derived(at?.band ?? lit);

  function point(e: PointerEvent) {
    const target = e.target;
    const box =
      e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : undefined;
    const i = target instanceof SVGElement ? Number(target.dataset["band"] ?? "NaN") : NaN;
    if (box === undefined || Number.isNaN(i)) {
      at = undefined;
      return;
    }
    at = { band: i, x: e.clientX - box.left, y: e.clientY - box.top };
  }

  function key(e: KeyboardEvent) {
    const n = inside.bands.length;
    const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
    if (["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) {
      const next = at === undefined ? (step > 0 ? 0 : n - 1) : (at.band + step + n) % n;
      const seg = bars[0]?.segments[next];
      at = { band: next, x: seg ? (seg.x0 + seg.x1) / 2 : 0, y: barTop(0) + BAR };
    } else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const valueText = $derived(
    band === undefined
      ? "Releases; arrow keys step through them"
      : `${band.name}: ${MEASURES.map((m) => `${m.label} ${formatShare(band.counts[m.id], inside.totals[m.id])}`).join(", ")}`,
  );
</script>

<ul class="font-chart mb-3 flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Releases">
  {#each inside.bands as b, k (b.key)}
    <li
      class="inline-flex cursor-default items-center gap-1.5 transition-opacity"
      class:opacity-40={on !== undefined && on !== k}
      title={b.name}
      onpointerenter={() => (lit = k)}
      onpointerleave={() => (lit = undefined)}
    >
      <span
        class="inline-block size-2.5 rounded-sm border border-ink"
        style:background-color={b.color}
      ></span>
      {b.short}
    </li>
  {/each}
</ul>

<div
  class="font-chart relative outline-none focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
  style:height="{height}px"
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="Each release's share of the dataset, counted four ways"
  aria-valuemin={0}
  aria-valuemax={inside.bands.length - 1}
  aria-valuenow={at?.band ?? 0}
  aria-valuetext={valueText}
  onkeydown={key}
  onblur={() => (at = undefined)}
  onpointermove={point}
  onpointerleave={() => (at = undefined)}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each bars as bar (bar.m.id)}
        {@const next = bars[bar.i + 1]}
        {#if next}
          {#each bar.segments as s, k (s.band.key)}
            {@const t = next.segments[k]}
            {#if t && (s.share > 0 || t.share > 0)}
              <path
                d={ribbon(s, t, bar.top + BAR, next.top)}
                fill={s.band.color}
                fill-opacity={on === undefined ? 0.45 : on === k ? 0.75 : 0.1}
                stroke={ink.primary}
                stroke-width="0.5"
                stroke-opacity={on === undefined ? 0.3 : on === k ? 0.8 : 0.1}
                data-band={k}
              />
            {/if}
          {/each}
        {/if}
        <text
          x={0}
          y={bar.top - 7}
          class="fill-ink stroke-page stroke-[3px] text-[13px] [paint-order:stroke]"
        >
          <tspan class="font-semibold">{bar.m.label}</tspan>
          <tspan class="fill-secondary" dx="6">{formatCount(bar.total)} {bar.m.unit}</tspan>
        </text>
        {#each bar.segments as s, k (s.band.key)}
          {#if s.x1 - s.x0 > 4}
            <!-- Outlined, as some colours are nearly as light as the ground; the outline is inside the box. -->
            <rect
              x={s.x0 + 0.5}
              y={bar.top + 0.5}
              width={s.x1 - s.x0 - 3}
              height={BAR - 1}
              rx="2"
              fill={s.band.color}
              stroke={ink.primary}
              opacity={on === undefined || on === k ? 1 : 0.3}
              data-band={k}
            />
            {#if s.pct !== ""}
              <text
                x={s.x0 + 4}
                y={bar.top + (s.name === "" ? BAR / 2 : 12)}
                dy="0.34em"
                fill={s.band.key === "" ? ink.light : palette.marker_color}
                class="pointer-events-none text-[11px]"
                opacity={on === undefined || on === k ? 1 : 0.4}
                >{#if s.name !== ""}<tspan>{s.name}</tspan><tspan
                    x={s.x0 + 4}
                    dy="1.15em"
                    class="font-semibold tabular-nums">{s.pct}</tspan
                  >{:else}<tspan class="font-semibold tabular-nums">{s.pct}</tspan>{/if}</text
              >
            {/if}
          {:else if s.share > 0}
            <!-- A sliver with no room inside an outline: the outline alone, still there to hover. -->
            <rect
              x={s.x0}
              y={bar.top}
              width={Math.max(1, s.x1 - s.x0 - 2)}
              height={BAR}
              fill={ink.primary}
              opacity={on === undefined || on === k ? 1 : 0.3}
              data-band={k}
            />
          {/if}
        {/each}
      {/each}
    </svg>

    {#if band && at}
      <Tip x={at.x} y={at.y} {width} {height}>
        <p class="flex items-start gap-1.5 font-semibold whitespace-normal">
          <span
            class="mt-1 inline-block size-2.5 shrink-0 rounded-sm border border-ink"
            style:background-color={band.color}
          ></span>
          {band.name}
        </p>
        {#if band.releases.length > 1}
          <p class="text-secondary">
            None holds more than {formatShare(band.peak, 1)} of any count; the table view lists them.
          </p>
        {/if}
        <table class="mt-1.5 w-full tabular-nums">
          <tbody>
            {#each MEASURES as m (m.id)}
              <tr>
                <td class="pr-2 text-secondary">{m.label}</td>
                <td class="pr-2 text-right">{formatCount(band.counts[m.id])}</td>
                <td class="w-10 text-right font-semibold"
                  >{formatShare(band.counts[m.id], inside.totals[m.id])}</td
                >
              </tr>
            {/each}
            {#if band.counts.values > 0}
              <tr class="border-t border-hairline">
                <td class="pt-0.5 pr-2 text-secondary">Versions per value</td>
                <td class="pt-0.5 pr-2 text-right"
                  >{(band.counts.versions / band.counts.values).toFixed(1)}</td
                >
                <td></td>
              </tr>
            {/if}
          </tbody>
        </table>
        {#if band.releases.length === 1 && band.releases[0]}
          {@const top = band.releases[0].top}
          <p class="mt-1.5 text-secondary">
            Most viewed: <span class="font-mono text-ink">{top.id}</span>, popularity {top.popularity},
            {top.title}.
          </p>
        {/if}
      </Tip>
    {/if}
  {/if}
</div>

<style>
  path,
  rect {
    transition:
      fill-opacity 120ms,
      opacity 120ms;
  }
</style>
