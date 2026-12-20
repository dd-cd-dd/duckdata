<script lang="ts">
  import { scaleLinear, scaleSqrt } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatChange, formatCount, formatMonth, formatR } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import type { Against, Metro, Shock } from "./model";

  let { data }: { data: Shock } = $props();

  const M = { top: 40, right: 18, bottom: 44, left: 44 } as const;
  const GAP = 44;
  const DOT = palette.categorical[0];
  let width = $state(0);
  /** Side by side above this width, one under the other below it. */
  const wide = $derived(width >= 600);
  const plotH = $derived(wide ? 380 : 280);

  /** The values' range out to whole steps of 5%. */
  const span = (values: readonly number[]): [number, number] => [
    Math.floor(Math.min(...values) * 20) / 20,
    Math.ceil(Math.max(...values) * 20) / 20,
  ];
  const yDomain = $derived(span(data.metros.map((m) => m.since)));
  const ys = $derived(scaleLinear().domain(yDomain).range([plotH, 0]));
  const yTicks = $derived(ys.ticks(6));

  // Both x axes are changes, drawn at one scale so the two clouds' slopes compare directly.
  const PANELS: readonly {
    readonly key: Against;
    readonly title: string;
    readonly short: string;
    readonly low: string;
    readonly high: string;
  }[] = [
    {
      key: "fall",
      title: "Against the fall, February to April 2020",
      short: "Against the fall, Feb–Apr 2020",
      low: "← fell further",
      high: "fell less →",
    },
    {
      key: "before",
      title: "Against the five years before, Feb 2015 to Feb 2020",
      short: "Against Feb 2015–Feb 2020",
      low: "← shrank",
      high: "grew faster →",
    },
  ];
  const domains = $derived({
    fall: span(data.metros.map((m) => m.fall)),
    before: span(data.metros.map((m) => m.before)),
  });
  const extent = (k: Against): number => domains[k][1] - domains[k][0];
  const perPoint = $derived(
    wide
      ? (width - M.left - M.right - GAP) / (extent("fall") + extent("before"))
      : (width - M.left - M.right) / Math.max(extent("fall"), extent("before")),
  );
  const layout = $derived(
    PANELS.map((p, i) => {
      const w = extent(p.key) * perPoint;
      const x0 = wide && i === 1 ? M.left + extent("fall") * perPoint + GAP : M.left;
      const y0 = wide || i === 0 ? M.top : M.top + plotH + M.bottom + M.top;
      const xs = scaleLinear().domain(domains[p.key]).range([0, w]);
      return { ...p, w, x0, y0, xs };
    }),
  );
  const height = $derived(wide ? M.top + plotH + M.bottom : 2 * (M.top + plotH + M.bottom));
  const rs = $derived(
    scaleSqrt()
      .domain([0, data.metros[0]?.jobs ?? 1])
      .range([0, wide ? 17 : 13]),
  );
  const radius = (m: Metro): number => Math.max(3, rs(m.jobs));
  /** The named metros, largest first so they claim label room first; a metro may hold two roles. */
  const named = $derived(
    [...new Set(Object.values(data.named))].toSorted((a, b) => b.jobs - a.jobs),
  );
  const codes = $derived(new Set(named.map((m) => m.code)));
  const xOf = (m: Metro, k: Against): number => (k === "fall" ? m.fall : m.before);

  // Labels for the named metros: right of the dot, else left of it, else nudged up or down a line,
  // and left off where every place collides with a label already set.
  interface Placed {
    readonly code: string;
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "end";
    readonly text: string;
    /** Left, top, right, bottom. */
    readonly box: readonly [number, number, number, number];
  }
  const SIDES: readonly Placed["anchor"][] = ["start", "end"];
  const labels = $derived(
    layout.map(({ key, w, xs }) => {
      const placed: Placed[] = [];
      for (const m of named) {
        const [cx, cy, r] = [xs(xOf(m, key)), ys(m.since), radius(m)];
        const tw = m.label.length * 6.2;
        const tries = [0, -12, 12].flatMap((dy) =>
          SIDES.map((anchor) => ({
            x: anchor === "start" ? cx + r + 3 : cx - r - 3,
            y: cy + dy,
            anchor,
          })),
        );
        const fit = tries.find(({ x, y, anchor }) => {
          const left = anchor === "start" ? x : x - tw;
          if (left < -M.left + 4 || left + tw > w + M.right) return false;
          return placed.every(
            ({ box: [l, t, rr, b] }) => left > rr || left + tw < l || y - 6 > b || y + 6 < t,
          );
        });
        if (fit === undefined) continue;
        const left = fit.anchor === "start" ? fit.x : fit.x - tw;
        placed.push({
          code: m.code,
          ...fit,
          text: m.label,
          box: [left, fit.y - 6, left + tw, fit.y + 6],
        });
      }
      return placed;
    }),
  );

  const fitLine = (k: Against, xs: (v: number) => number): string => {
    const { slope, intercept } = data.fits[k];
    const [a, b] = domains[k];
    return `M${xs(a).toFixed(1)},${ys(intercept + slope * a).toFixed(1)}L${xs(b).toFixed(1)},${ys(intercept + slope * b).toFixed(1)}`;
  };

  let hovered = $state<{ readonly metro: Metro; readonly panel: number }>();
  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: { metro: Metro; panel: number; d: number } | undefined;
    layout.forEach(({ key, x0, y0, xs }, panel) => {
      for (const m of data.metros) {
        // Less than the full radius, so a small dot over a big one can still be reached.
        const d =
          Math.hypot(x0 + xs(xOf(m, key)) - px, y0 + ys(m.since) - py) - Math.min(4, radius(m));
        if (d < 16 && (best === undefined || d < best.d)) best = { metro: m, panel, d };
      }
    });
    hovered = best && { metro: best.metro, panel: best.panel };
  }
  const month = $derived(formatMonth(data.latest));
</script>

<p class="font-chart text-xs text-secondary">
  ↑ Jobs in {formatMonth(data.latest, true)}{data.latest.preliminary ? " (preliminary)" : ""} against
  February 2020; shaded, still fewer
</p>
<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="img"
      aria-label="Scatter of {data.metros
        .length} U.S. metros: change in jobs from February 2020 to {month} against the fall from February to April 2020, and against growth from 2015 to 2020"
      class="touch-none select-none"
      onpointermove={move}
      onpointerleave={() => (hovered = undefined)}
    >
      {#each layout as { key, title, short, low, high, w, x0, y0, xs }, i (key)}
        <g transform="translate({x0},{y0})">
          <text x={0} y={-22} class="text-[12px] font-semibold" fill={ink.primary}
            >{w > 330 ? title : short}</text
          >
          <text x={0} y={-8} class="text-[11px]" fill={ink.secondary}
            >correlation {formatR(data.fits[key].r)}</text
          >
          <rect x={0} y={ys(0)} width={w} height={plotH - ys(0)} fill={ink.track} />
          {#each yTicks as t (t)}
            <line x1={0} x2={w} y1={ys(t)} y2={ys(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
            {#if i === 0 || !wide}
              <text
                x={-6}
                y={ys(t)}
                dy="0.32em"
                text-anchor="end"
                class="text-[11px] tabular-nums"
                fill={ink.secondary}>{formatChange(t, 0)}</text
              >
            {/if}
          {/each}
          {#each xs.ticks(Math.max(2, Math.round(w / 70))) as t (t)}
            <text
              x={xs(t)}
              y={plotH + 16}
              text-anchor="middle"
              class="text-[11px] tabular-nums"
              fill={ink.secondary}>{formatChange(t, 0)}</text
            >
          {/each}
          <text x={0} y={plotH + 32} class="text-[11px]" fill={ink.secondary}>{low}</text>
          <text x={w} y={plotH + 32} text-anchor="end" class="text-[11px]" fill={ink.secondary}
            >{high}</text
          >
          <path d={fitLine(key, xs)} stroke={ink.tinted} stroke-width={1} fill="none" />
          {#each data.metros as m (m.code)}
            {@const marked = codes.has(m.code)}
            <circle
              cx={xs(xOf(m, key))}
              cy={ys(m.since)}
              r={radius(m)}
              fill={DOT}
              fill-opacity={marked ? 1 : 0.6}
              stroke={ink.primary}
              stroke-width={marked ? 1.5 : 0.5}
            />
          {/each}
          {#each labels[i] ?? [] as l (l.code)}
            <text
              x={l.x}
              y={l.y}
              dy="0.32em"
              text-anchor={l.anchor}
              class="text-[11px]"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width={3}
              paint-order="stroke">{l.text}</text
            >
          {/each}
          {#if hovered}
            {@const m = hovered.metro}
            <!-- A white ring edged in black, as the named dots have black ones. -->
            {#each [{ stroke: ink.primary, w: 4.5 }, { stroke: ink.light, w: 2.5 }] as ring (ring.w)}
              <circle
                cx={xs(xOf(m, key))}
                cy={ys(m.since)}
                r={radius(m) + 2}
                fill="none"
                stroke={ring.stroke}
                stroke-width={ring.w}
              />
            {/each}
          {/if}
        </g>
      {/each}
    </svg>

    {#if hovered}
      {@const m = hovered.metro}
      {@const p = layout[hovered.panel]}
      {#if p}
        <Tip
          {...beside(p.x0 + p.xs(xOf(m, p.key)), width, radius(m) + 12)}
          top={p.y0 + Math.max(0, ys(m.since) - 40)}
          title={m.name}
          sub="{formatCount(m.jobs)} jobs in February 2020"
          facts={[
            { label: `Feb 2020 to ${month}`, value: formatChange(m.since), strong: true },
            { label: "Feb to Apr 2020", value: formatChange(m.fall) },
            { label: "Feb 2015 to Feb 2020", value: formatChange(m.before) },
          ]}
        />
      {/if}
    {/if}
  {/if}
</div>
