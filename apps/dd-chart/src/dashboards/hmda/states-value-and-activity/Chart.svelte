<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink, palette } from "../../../palette";
  import { formatAmount, formatChange, formatCount } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import type { Comparison } from "./load";

  let { comparison }: { comparison: Comparison } = $props();
  const states = $derived(comparison.states);
  const [FROM, TO] = $derived([comparison.from, comparison.to]);

  interface Box {
    readonly x0: number;
    readonly y0: number;
    readonly x1: number;
    readonly y1: number;
  }

  let width = $state(0);
  const narrow = $derived(width < 560);
  const height = $derived(narrow ? 420 : 500);
  const pad = { top: 34, right: 18, bottom: 50, left: 46 };

  const values = $derived(states.map((s) => s.from.value));
  const changes = $derived(states.map((s) => s.change));
  const span = $derived([Math.min(...values) * 0.9, Math.max(...values) * 1.1] as const);
  const x = $derived(
    scaleLog()
      .domain(span)
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const y = $derived(
    scaleLinear()
      .domain([Math.min(0, ...changes) - 0.04, Math.max(0, ...changes) + 0.04])
      .nice()
      .range([height - pad.bottom, pad.top]),
  );
  /** Every dot is the same size: the states are the units, whatever their volume. */
  const R = 4.5;

  /** Each the double of the one before. */
  const xTicks = $derived([150e3, 300e3, 600e3].filter((t) => t >= span[0] && t <= span[1]));
  const yTicks = $derived(y.ticks(4));

  const fit = $derived.by(() => {
    const [lo, hi] = [Math.min(...values), Math.max(...values)];
    const at = (v: number) => comparison.fit.intercept + comparison.fit.slope * Math.log10(v);
    return { x1: x(lo), y1: y(at(lo)), x2: x(hi), y2: y(at(hi)) };
  });

  // A dot carries its postal code in the first of eight spots around it that hits no dot and no
  // label placed before it, off the trend line if it can be; states with more records are placed
  // first. With no clear spot it has none.
  const labels = $derived.by(() => {
    const w = TEXT.markLabel * 1.45;
    const h = TEXT.markLabel;
    const dots: Box[] = states.map((s) => {
      const [cx, cy, rr] = [x(s.from.value), y(s.change), R];
      return { x0: cx - rr, y0: cy - rr, x1: cx + rr, y1: cy + rr };
    });
    const placed: Box[] = [];
    const trend: Box[] = Array.from({ length: 101 }, (_, i) => {
      const [lx, ly] = [
        fit.x1 + ((fit.x2 - fit.x1) * i) / 100,
        fit.y1 + ((fit.y2 - fit.y1) * i) / 100,
      ];
      return { x0: lx - 2, y0: ly - 2, x1: lx + 2, y1: ly + 2 };
    });
    const overlap = (a: Box, b: Box): number =>
      Math.max(0, Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0)) *
      Math.max(0, Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0));
    const out: Record<string, { readonly x: number; readonly y: number }> = {};
    for (const s of states.toSorted((a, b) => b.to.records - a.to.records)) {
      const [cx, cy, rr] = [x(s.from.value), y(s.change), R + 2];
      const d = rr * Math.SQRT1_2;
      const spots = [
        [cx + rr + w / 2, cy],
        [cx - rr - w / 2, cy],
        [cx, cy - rr - h / 2],
        [cx, cy + rr + h / 2],
        [cx + d + w / 2, cy - d - h / 2],
        [cx - d - w / 2, cy - d - h / 2],
        [cx + d + w / 2, cy + d + h / 2],
        [cx - d - w / 2, cy + d + h / 2],
      ] as const;
      let best = { x: cx, y: cy, cost: Infinity };
      for (const [lx, ly] of spots) {
        const box = { x0: lx - w / 2, y0: ly - h / 2, x1: lx + w / 2, y1: ly + h / 2 };
        const edge = box.x0 < 0 || box.x1 > width || box.y0 < 0 || box.y1 > height - pad.bottom;
        if (edge || [...dots, ...placed].some((other) => overlap(box, other) > 0)) continue;
        const cost = trend.reduce((sum, other) => sum + overlap(box, other), 0);
        if (cost < best.cost) best = { x: lx, y: ly, cost };
        if (cost === 0) break;
      }
      if (best.cost === Infinity) continue;
      placed.push({
        x0: best.x - w / 2,
        y0: best.y - h / 2,
        x1: best.x + w / 2,
        y1: best.y + h / 2,
      });
      out[s.code] = { x: best.x, y: best.y };
    }
    return out;
  });

  // The state under the pointer or the keyboard.
  let pick = $state<string>();
  const picked = $derived(states.find((s) => s.code === pick));

  function nearest(px: number, py: number): string | undefined {
    let best = { code: "", d: Infinity };
    for (const s of states) {
      const d = Math.hypot(x(s.from.value) - px, y(s.change) - py) - R;
      if (d < best.d) best = { code: s.code, d };
    }
    return best.d < 24 ? best.code : undefined;
  }

  function onkeydown(e: KeyboardEvent) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const i = states.findIndex((s) => s.code === pick);
    const next =
      i < 0
        ? e.key === "ArrowRight"
          ? 0
          : states.length - 1
        : Math.max(0, Math.min(states.length - 1, i + (e.key === "ArrowRight" ? 1 : -1)));
    pick = states[next]?.code;
  }

  const said = $derived(
    picked
      ? `${picked.name}: ${formatChange(picked.change)} records, ${formatCount(picked.from.records)} in ${String(FROM)} and ${formatCount(picked.to.records)} in ${String(TO)}; median value ${formatAmount(picked.from.value)} then ${formatAmount(picked.to.value)}`
      : "",
  );
  const DOT = palette.categorical[0];
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg
      {width}
      {height}
      role="application"
      tabindex="0"
      aria-label="Each state's change in HMDA records from {String(FROM)} to {String(
        TO,
      )} against its median property value in {String(
        FROM,
      )}. Left and right arrow keys step through the states from cheapest to dearest."
      class="{FOCUS} touch-pan-y"
      onpointermove={(e) => (pick = nearest(e.offsetX, e.offsetY))}
      onpointerleave={() => (pick = undefined)}
      onblur={() => (pick = undefined)}
      {onkeydown}
    >
      {#each yTicks as t (t)}
        <line
          x1={pad.left}
          x2={width - pad.right}
          y1={y(t)}
          y2={y(t)}
          stroke={t === 0 ? ink.mixed : ink.hairline}
        />
        <text x={pad.left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick"
          >{formatChange(t)}</text
        >
      {/each}
      {#each xTicks as t (t)}
        <line
          x1={x(t)}
          x2={x(t)}
          y1={height - pad.bottom}
          y2={height - pad.bottom + 5}
          stroke={ink.axis}
        />
        <text x={x(t)} y={height - pad.bottom + 18} text-anchor="middle" class="tick"
          >{formatAmount(t)}</text
        >
      {/each}
      <text
        x={(pad.left + width - pad.right) / 2}
        y={height - 6}
        text-anchor="middle"
        class="axis-title">Median home value in {FROM} (log scale)</text
      >
      <text x="0" y="12" class="axis-title">Change in records, {FROM} to {TO}</text>
      <line {...fit} stroke={ink.mixed} stroke-width="2" stroke-linecap="round" />
      {#each states.toSorted((a, b) => b.to.records - a.to.records) as s (s.code)}
        <circle
          cx={x(s.from.value)}
          cy={y(s.change)}
          r={R}
          fill={DOT}
          opacity={picked && picked !== s ? 0.25 : 1}
          stroke={picked === s ? ink.primary : ink.surface}
          stroke-width={picked === s ? 2.5 : 1}
        />
      {/each}
      {#each states as s (s.code)}
        {@const at = labels[s.code]}
        {#if at}
          <text
            x={at.x}
            y={at.y}
            dy="0.35em"
            text-anchor="middle"
            class={["mark-label", picked === s ? "fill-ink font-semibold" : "fill-tinted"]}
            opacity={picked && picked !== s ? 0.35 : 1}>{s.code}</text
          >
        {/if}
      {/each}
    </svg>
  {/if}
  <p class="sr-only" aria-live="polite">{said}</p>
  {#if picked}
    {@const py = y(picked.change)}
    <Tip
      {...beside(x(picked.from.value), width)}
      top={Math.min(height - 130, Math.max(0, py + R + 8))}
      title="{picked.name} · {picked.code}"
    >
      <table>
        <thead class="text-secondary">
          <tr>
            <th></th>
            <th class="pl-3 text-right font-normal">{FROM}</th>
            <th class="pl-3 text-right font-normal">{TO}</th>
            <th class="pl-3 text-right font-normal">Change</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>HMDA records</td>
            <td class="pl-3 text-right">{formatCount(picked.from.records)}</td>
            <td class="pl-3 text-right">{formatCount(picked.to.records)}</td>
            <td class="pl-3 text-right font-semibold">{formatChange(picked.change)}</td>
          </tr>
          <tr>
            <td>Median value</td>
            <td class="pl-3 text-right">{formatAmount(picked.from.value)}</td>
            <td class="pl-3 text-right">{formatAmount(picked.to.value)}</td>
            <td class="pl-3 text-right">{formatChange(picked.valueChange)}</td>
          </tr>
        </tbody>
      </table>
    </Tip>
  {/if}
</div>
