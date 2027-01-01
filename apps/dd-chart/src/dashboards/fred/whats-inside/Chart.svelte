<script lang="ts">
  import { palette } from "../../../palette";
  import { formatCount, formatShare, textWidth } from "../format";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import { MEASURES, type Inside } from "./load";

  let { inside }: { inside: Inside } = $props();

  let width = $state(0);
  const LABEL = 24;
  const BAR = 34;
  const RIBBON = 44;
  const height = MEASURES.length * (LABEL + BAR + RIBBON) - RIBBON;

  // Each bar lays the bands end to end at their share of the measure's total, 2px of page between
  // neighbours. A sliver is never under 1px, so it is still there to hover.
  const bars = $derived(
    MEASURES.map((m, i) => {
      const total = inside.totals[m.id];
      let end = 0;
      const segments = inside.bands.map((band) => {
        const x0 = end;
        end += (band[m.id] / total) * width;
        const share = formatShare(band[m.id], total);
        return {
          band,
          x0,
          x1: band[m.id] > 0 ? Math.max(x0 + 1, end - 2) : x0,
          /** The share, or "" when it does not fit inside. */
          label: textWidth(share) <= end - x0 - 10 ? share : "",
        };
      });
      return { m, top: i * (LABEL + BAR + RIBBON) + LABEL, total, segments };
    }),
  );

  // What the pointer or keyboard is on: a band, with where to put its tooltip.
  let at = $state<{ readonly band: number; readonly x: number; readonly y: number }>();
  const band = $derived(at === undefined ? undefined : inside.bands[at.band]);
  /** The band whose legend entry is pointed at: lit like a hovered one, no tooltip. */
  let lit = $state<number>();
  const on = $derived(at?.band ?? lit);

  function point(x: number, y: number, target: EventTarget | null) {
    const k = target instanceof SVGElement ? target.dataset["band"] : undefined;
    at = k === undefined ? undefined : { band: Number(k), x, y };
  }

  function key(e: KeyboardEvent) {
    if (["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) {
      const n = inside.bands.length;
      const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
      const next = ((at?.band ?? Math.min(-step, 0)) + step + n) % n;
      const seg = bars[0]?.segments[next];
      at = { band: next, x: seg ? (seg.x0 + seg.x1) / 2 : 0, y: LABEL + BAR };
    } else if (e.key === "Escape") at = undefined;
    else return;
    e.preventDefault();
  }

  const valueText = $derived(
    band === undefined
      ? "Releases; arrow keys step through them"
      : `${band.name}: ${MEASURES.map((m) => `${m.label} ${formatShare(band[m.id], inside.totals[m.id])}`).join(", ")}`,
  );
</script>

<ul class="font-chart mb-3 flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label="Releases">
  {#each inside.bands as b, k (b.name)}
    <li
      class="inline-flex cursor-default items-center gap-1.5 transition-opacity"
      class:opacity-40={on !== undefined && on !== k}
      title={b.name}
      onpointerenter={() => (lit = k)}
      onpointerleave={() => (lit = undefined)}
    >
      <span class="inline-block size-2.5 rounded-sm" style:background-color={b.color}></span>
      {b.short}
    </li>
  {/each}
</ul>

<div
  class="font-chart relative focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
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
  {...pointing(point, () => (at = undefined))}
>
  {#if width > 0}
    <svg {width} {height} class="block select-none" aria-hidden="true">
      {#each bars as { m, top, total, segments }, i (m.id)}
        {#each segments as a, k (a.band.name)}
          {@const b = bars[i + 1]?.segments[k]}
          {#if b}
            {@const [y0, y1] = [top + BAR, top + BAR + LABEL + RIBBON]}
            {@const mid = (y0 + y1) / 2}
            <path
              d={`M${[a.x0, y0].join()}H${String(a.x1)}C${[a.x1, mid, b.x1, mid, b.x1, y1].join()}H${String(b.x0)}C${[b.x0, mid, a.x0, mid, a.x0, y0].join()}Z`}
              fill={a.band.color}
              fill-opacity={on === undefined ? 0.45 : on === k ? 0.75 : 0.1}
              data-band={k}
            />
          {/if}
        {/each}
        <text x={0} y={top - 7} class="axis-title stroke-surface stroke-[3px] [paint-order:stroke]">
          {m.label}
          <tspan class="tick" dx="4">{formatCount(total)} {m.note}</tspan>
        </text>
        {#each segments as { band, x0, x1, label }, k (band.name)}
          <g opacity={on === undefined || on === k ? 1 : 0.3}>
            <rect
              x={x0}
              y={top}
              width={x1 - x0}
              height={BAR}
              rx="2"
              fill={band.color}
              data-band={k}
            />
            <text
              x={x0 + 4}
              y={top + BAR / 2}
              dy="0.34em"
              fill={palette.marker_color}
              class="mark-label pointer-events-none tabular-nums">{label}</text
            >
          </g>
        {/each}
      {/each}
    </svg>

    {#if band && at}
      <Tip x={at.x} y={at.y} {width} {height}>
        <p class="flex items-start gap-1.5 font-semibold whitespace-normal">
          <span
            class="mt-1 inline-block size-2.5 shrink-0 rounded-sm"
            style:background-color={band.color}
          ></span>
          {band.name}
        </p>
        <table class="mt-1.5 w-full tabular-nums">
          <tbody>
            {#each MEASURES as m (m.id)}
              <tr>
                <td class="pr-2 text-secondary">{m.label}</td>
                <td class="pr-2 text-right">{formatCount(band[m.id])}</td>
                <td class="w-10 text-right font-semibold"
                  >{formatShare(band[m.id], inside.totals[m.id])}</td
                >
              </tr>
            {/each}
            <tr class="border-t border-hairline">
              <td class="pt-0.5 pr-2 text-secondary">Versions per value</td>
              <td class="pt-0.5 pr-2 text-right">{(band.versions / band.values).toFixed(1)}</td>
              <td></td>
            </tr>
          </tbody>
        </table>
        <p class="mt-1.5 text-secondary">{band.detail}</p>
      </Tip>
    {/if}
  {/if}
</div>

<style>
  path,
  g {
    transition:
      fill-opacity 120ms,
      opacity 120ms;
  }
</style>
