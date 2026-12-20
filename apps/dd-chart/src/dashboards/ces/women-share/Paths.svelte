<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { BASE, type Lines, type Sector } from "./model";

  // Each supersector's path through (women's share inside it, its share of all jobs), year by year:
  // grey up to BASE, yellow edged in ink after. Across is change inside an industry, up and down is the mix.
  let { lines }: { lines: Lines } = $props();

  const YELLOW = palette.categorical[1];
  const id = $props.id();
  let width = $state(0);
  const height = 400;
  const [top, bottom, left, right] = [12, 40, 44, 12];
  const last = $derived(lines.years.length - 1);
  const xEnd = $derived(Math.max(left + 1, width - right));
  const x = $derived(
    scaleLinear()
      .domain([0, Math.ceil(Math.max(...lines.sectors.flatMap((s) => s.shares)) * 10) / 10])
      .range([left, xEnd]),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, Math.ceil(Math.max(...lines.sectors.flatMap((s) => s.weights)) * 20) / 20])
      .range([height - bottom, top]),
  );
  const path = (s: Sector, from: number, to: number) =>
    s.shares
      .slice(from, to + 1)
      .map(
        (v, i) =>
          `${i === 0 ? "M" : "L"}${x(v).toFixed(1)},${y(s.weights[i + from] ?? 0).toFixed(1)}`,
      )
      .join("");
  const end = (s: Sector) => [x(s.shares[last] ?? 0), y(s.weights[last] ?? 0)] as const;

  /**
   * Each end gets its name beside it: of six spots around the dot, one that clears every name and
   * end dot already placed and covers the fewest points of any path, the moved-most sectors first.
   */
  const labels = $derived.by(() => {
    type Box = readonly [number, number, number, number];
    // A path point within 4 px of a name's box counts against it, so names keep off the lines.
    const hits = (box: Box, px: number, py: number) =>
      px >= box[0] - 4 && px <= box[2] + 4 && py >= box[1] - 4 && py <= box[3] + 4;
    const overlaps = (p: Box, q: Box) =>
      !(p[2] < q[0] || p[0] > q[2] || p[3] < q[1] || p[1] > q[3]);
    const taken: Box[] = lines.sectors.map((s) => {
      const [cx, cy] = end(s);
      return [cx - 5, cy - 5, cx + 5, cy + 5];
    });
    // Every path, sampled at quarter steps between its years, as what a name should not cover.
    const points = lines.sectors.flatMap((s) =>
      s.shares
        .slice(1)
        .flatMap((v, i) =>
          [0, 0.25, 0.5, 0.75].map(
            (t) =>
              [
                x((s.shares[i] ?? 0) + t * (v - (s.shares[i] ?? 0))),
                y((s.weights[i] ?? 0) + t * ((s.weights[i + 1] ?? 0) - (s.weights[i] ?? 0))),
              ] as const,
          ),
        ),
    );
    const kept: { code: string; x: number; y: number; anchor: "start" | "end"; text: string }[] =
      [];
    const moved = (s: Sector) => Math.abs((s.weights[last] ?? 0) - (s.weights[lines.base] ?? 0));
    for (const s of [...lines.sectors].sort((a, b) => moved(b) - moved(a))) {
      const [cx, cy] = end(s);
      const own = lines.sectors.indexOf(s);
      const w = s.short.length * 6.2;
      const spots: readonly { anchor: "start" | "end"; x: number; y: number; box: Box }[] = [
        { anchor: "start", x: cx + 8, y: cy + 4, box: [cx + 7, cy - 7, cx + 9 + w, cy + 6] },
        { anchor: "end", x: cx - 8, y: cy + 4, box: [cx - 9 - w, cy - 7, cx - 7, cy + 6] },
        { anchor: "start", x: cx - 4, y: cy - 9, box: [cx - 5, cy - 20, cx - 3 + w, cy - 7] },
        { anchor: "start", x: cx - 4, y: cy + 17, box: [cx - 5, cy + 6, cx - 3 + w, cy + 19] },
        { anchor: "end", x: cx + 4, y: cy - 9, box: [cx + 3 - w, cy - 20, cx + 5, cy - 7] },
        { anchor: "end", x: cx + 4, y: cy + 17, box: [cx + 3 - w, cy + 6, cx + 5, cy + 19] },
      ];
      const fit = spots
        .filter(
          ({ box }) =>
            box[0] >= 0 &&
            box[2] <= width &&
            box[1] >= 0 &&
            box[3] <= height - bottom + 4 &&
            taken.every((t, i) => i === own || !overlaps(box, t)),
        )
        .map((spot) => ({ spot, cost: points.filter(([px, py]) => hits(spot.box, px, py)).length }))
        .reduce<{ spot: (typeof spots)[number]; cost: number } | undefined>(
          (best, c) => (best === undefined || c.cost < best.cost ? c : best),
          undefined,
        )?.spot;
      if (fit !== undefined) {
        taken.push(fit.box);
        kept.push({ code: s.code, x: fit.x, y: fit.y, anchor: fit.anchor, text: s.short });
      }
    }
    return kept;
  });

  let active = $state.raw<Sector | undefined>(undefined);
  function point(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const box = e.currentTarget.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: { s: Sector; d: number } | undefined;
    for (const s of lines.sectors)
      s.shares.forEach((v, i) => {
        const d = Math.hypot(x(v) - px, y(s.weights[i] ?? 0) - py);
        if (d < 20 && (best === undefined || d < best.d)) best = { s, d };
      });
    active = best?.s;
  }
  const byShare = $derived(
    [...lines.sectors].sort((a, b) => (a.shares[last] ?? 0) - (b.shares[last] ?? 0)),
  );
  function key(e: KeyboardEvent) {
    const i = active === undefined ? -1 : byShare.indexOf(active);
    const to =
      e.key === "ArrowRight" || e.key === "ArrowDown"
        ? Math.min(byShare.length - 1, i + 1)
        : e.key === "ArrowLeft" || e.key === "ArrowUp"
          ? Math.max(0, i - 1)
          : undefined;
    if (to === undefined) return;
    e.preventDefault();
    active = byShare[to];
  }
  const marks = $derived([lines.years[0] ?? 0, BASE, lines.years[last] ?? 0]);
  const tip = $derived(active === undefined ? undefined : end(active));
</script>

<div bind:clientWidth={width} class="font-chart relative">
  <div
    class="mb-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-secondary"
    aria-hidden="true"
  >
    <span class="inline-flex items-center gap-1.5"
      ><svg width="22" height="8"
        ><line x1="1" x2="21" y1="4" y2="4" stroke={ink.mixed} stroke-width="1.5" /><circle
          cx="4"
          cy="4"
          r="2.5"
          fill={ink.light}
          stroke={ink.mixed}
          stroke-width="1.5"
        /></svg
      >{lines.years[0]} to {BASE}</span
    >
    <span class="inline-flex items-center gap-1.5"
      ><svg width="22" height="8"
        ><line x1="0" x2="22" y1="4" y2="4" stroke={ink.primary} stroke-width="4" /><line
          x1="1"
          x2="21"
          y1="4"
          y2="4"
          stroke={YELLOW}
          stroke-width="2.5"
        /><circle cx="18" cy="4" r="3.5" fill={YELLOW} stroke={ink.primary} /></svg
      >{BASE} to {lines.years[last]}</span
    >
  </div>
  <svg
    {width}
    {height}
    role="listbox"
    aria-activedescendant={active === undefined ? undefined : `${id}-${active.code}`}
    aria-label="Each supersector's women's share against its share of all jobs, {lines
      .years[0]} to {lines.years[last]}; arrow keys step through the supersectors"
    class="block touch-none outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    tabindex="0"
    onpointermove={point}
    onpointerleave={() => (active = undefined)}
    onkeydown={key}
    onfocus={() => (active ??= byShare.at(-1))}
    onblur={() => (active = undefined)}
  >
    <g font-size={11} fill={ink.secondary} class="tabular-nums">
      {#each y.ticks(5) as t (t)}
        <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
        <text x={left - 6} y={y(t) + 4} text-anchor="end">{Math.round(t * 100)}%</text>
      {/each}
      {#each x.ticks(8) as t (t)}
        <text x={x(t)} y={height - bottom + 16} text-anchor="middle">{Math.round(t * 100)}%</text>
      {/each}
      <text x={(left + xEnd) / 2} y={height - 4} text-anchor="middle"
        >Women's share of the supersector's jobs</text
      >
      <text transform="translate(11 {(top + height - bottom) / 2}) rotate(-90)" text-anchor="middle"
        >Share of all jobs</text
      >
    </g>
    <line x1={x(0.5)} x2={x(0.5)} y1={top} y2={y.range()[0]} stroke={ink.secondary} />
    <text x={x(0.5) + 4} y={top + 10} font-size={11} fill={ink.secondary}>half</text>

    {#each lines.sectors as s (s.code)}
      {@const faded = active !== undefined && active !== s}
      <g
        opacity={faded ? 0.2 : 1}
        role="option"
        id="{id}-{s.code}"
        aria-selected={active === s}
        aria-label="{s.name}: women {formatPercent(s.shares[0] ?? 0)} in {lines
          .years[0]}, {formatPercent(s.shares[lines.base] ?? 0)} in {BASE}, {formatPercent(
          s.shares[last] ?? 0,
        )} in {lines.years[last]}; of all jobs {formatPercent(s.weights[0] ?? 0)}, {formatPercent(
          s.weights[lines.base] ?? 0,
        )}, {formatPercent(s.weights[last] ?? 0)}"
      >
        <path
          d={path(s, 0, lines.base)}
          fill="none"
          stroke={ink.mixed}
          stroke-width={1.5}
          stroke-linejoin="round"
        />
        <path
          d={path(s, lines.base, last)}
          fill="none"
          stroke={ink.primary}
          stroke-width={4}
          stroke-linejoin="round"
        />
        <path
          d={path(s, lines.base, last)}
          fill="none"
          stroke={YELLOW}
          stroke-width={2.5}
          stroke-linejoin="round"
        />
        <circle
          cx={x(s.shares[0] ?? 0)}
          cy={y(s.weights[0] ?? 0)}
          r={2.5}
          fill={ink.light}
          stroke={ink.mixed}
          stroke-width={1.5}
        />
        <circle
          cx={x(s.shares[lines.base] ?? 0)}
          cy={y(s.weights[lines.base] ?? 0)}
          r={3}
          fill={ink.mixed}
        />
        <circle cx={end(s)[0]} cy={end(s)[1]} r={4} fill={YELLOW} stroke={ink.primary} />
      </g>
    {/each}
    <g font-size={11} fill={ink.primary}>
      {#each labels as l (l.code)}
        <text
          x={l.x}
          y={l.y}
          text-anchor={l.anchor}
          opacity={active !== undefined && active.code !== l.code ? 0.25 : 1}
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width={3}>{l.text}</text
        >
      {/each}
    </g>
  </svg>

  {#if active !== undefined && tip !== undefined}
    {@const s = active}
    <Tip
      title={s.name}
      facts={marks.map((year) => {
        const i = lines.years.indexOf(year);
        return {
          label: String(year),
          value: `${formatPercent(s.shares[i] ?? 0)} women · ${formatPercent(s.weights[i] ?? 0)} of all jobs`,
          strong: i === last,
        };
      })}
      width="w-72"
      at={{
        left: tip[0] > width / 2 ? Math.max(0, tip[0] - 300) : tip[0] + 12,
        top: Math.max(0, Math.min(height - 110, tip[1] + 12)),
      }}
    />
  {/if}
</div>
