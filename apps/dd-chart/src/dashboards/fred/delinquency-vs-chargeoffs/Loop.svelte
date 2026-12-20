<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { COLORS, GROUPS, NAMES, type Group, type Year } from "./load";
  import Tip from "../Tip.svelte";
  import Readout from "./Readout.svelte";

  // Each group's years joined in order through (delinquency, charge-off), on one shared scale, so
  // the big banks' loop and the rest's are drawn to the same size. Arrowheads on the long segments
  // give the direction of travel; every year that has room carries its label.
  let { years, active = $bindable() }: { years: readonly Year[]; active: number | undefined } =
    $props();

  let width = $state(0);
  let here = $state(false);
  const height = 440;
  const [top, bottom, left, right] = [12, 40, 40, 16];
  const xEnd = $derived(Math.max(left + 1, width - right));
  const all = $derived(years.flatMap((y) => GROUPS.map((g) => y[g])));
  const x = $derived(
    scaleLinear()
      .domain([0, Math.ceil(Math.max(...all.map((r) => r.delinquency)))])
      .range([left, xEnd]),
  );
  const y = $derived(
    scaleLinear()
      .domain([
        Math.min(0, Math.floor(Math.min(...all.map((r) => r.chargeOff)) * 4) / 4),
        Math.ceil(Math.max(...all.map((r) => r.chargeOff)) * 2) / 2,
      ])
      .range([height - bottom, top]),
  );
  const at = (d: Year, g: Group) => [x(d[g].delinquency), y(d[g].chargeOff)] as const;

  /** An arrowhead mid-way along every segment long enough to hold one clear of its dots. */
  const arrows = $derived(
    GROUPS.flatMap((g) =>
      years.slice(1).flatMap((d, i) => {
        const prev = years[i];
        if (prev === undefined) return [];
        const [[x0, y0], [x1, y1]] = [at(prev, g), at(d, g)];
        return Math.hypot(x1 - x0, y1 - y0) < 36
          ? []
          : [
              {
                key: `${g}${String(d.year)}`,
                g,
                x: (x0 + x1) / 2,
                y: (y0 + y1) / 2,
                angle: (Math.atan2(y1 - y0, x1 - x0) * 180) / Math.PI,
              },
            ];
      }),
    ),
  );

  /**
   * Each group's name above its highest point, then year labels: the latest year, and every year
   * from the start of the group's crisis (the first of the unbroken run of years around its worst
   * that wrote off at least a tenth as much) whose point stands clear of its neighbours. The most
   * isolated go first, each on the first of six spots around it that clears every dot and label
   * placed so far. The calm years bunched near the origin go unlabelled; the tooltip names them.
   */
  const labels = $derived.by(() => {
    type Box = readonly [number, number, number, number];
    const overlaps = (p: Box, q: Box) =>
      !(p[2] < q[0] || p[0] > q[2] || p[3] < q[1] || p[1] > q[3]);
    const points = GROUPS.flatMap((g) => years.map((d, i) => ({ g, i, d, xy: at(d, g) })));
    const near = (p: (typeof points)[number]) =>
      Math.min(
        ...[years[p.i - 1], years[p.i + 1]].flatMap((n) =>
          n === undefined ? [] : [Math.hypot(at(n, p.g)[0] - p.xy[0], at(n, p.g)[1] - p.xy[1])],
        ),
      );
    const highest = (g: Group) =>
      points.filter((p) => p.g === g).reduce((best, p) => (p.xy[1] < best.xy[1] ? p : best));
    const onset = (g: Group): number => {
      const top = highest(g).i;
      const floor = (years[top]?.[g].chargeOff ?? 0) / 10;
      let i = top;
      while ((years[i - 1]?.[g].chargeOff ?? -Infinity) >= floor) i -= 1;
      return i;
    };
    const from = { large: onset("large"), other: onset("other") };
    const wanted = [
      ...GROUPS.map((g) => ({ p: highest(g), name: true, text: NAMES[g] })),
      ...points
        .filter((p) => p.i === years.length - 1 || (p.i >= from[p.g] && near(p) >= 10))
        .sort((a, b) => near(b) - near(a))
        .map((p) => ({ p, name: false, text: String(p.d.year) })),
    ];
    const taken: Box[] = points.map(({ xy: [cx, cy] }) => [cx - 3, cy - 3, cx + 3, cy + 3]);
    return wanted.flatMap(({ p, name, text }) => {
      const [cx, cy] = p.xy;
      const w = text.length * (name ? 6.6 : 6);
      const spots: readonly { anchor: "start" | "end"; x: number; y: number; box: Box }[] = [
        { anchor: "start", x: cx + 6, y: cy + 4, box: [cx + 5, cy - 6, cx + 7 + w, cy + 6] },
        { anchor: "end", x: cx - 6, y: cy + 4, box: [cx - 7 - w, cy - 6, cx - 5, cy + 6] },
        { anchor: "start", x: cx + 2, y: cy - 7, box: [cx + 1, cy - 17, cx + 3 + w, cy - 5] },
        { anchor: "end", x: cx - 2, y: cy - 7, box: [cx - 3 - w, cy - 17, cx - 1, cy - 5] },
        { anchor: "start", x: cx + 2, y: cy + 15, box: [cx + 1, cy + 5, cx + 3 + w, cy + 17] },
        { anchor: "end", x: cx - 2, y: cy + 15, box: [cx - 3 - w, cy + 5, cx - 1, cy + 17] },
      ];
      // A name sits above or below its point, out of the way of the year beside it.
      const fit = (name ? [spots[3], spots[2], spots[5], spots[4]] : spots).find(
        (spot) =>
          spot !== undefined &&
          spot.box[0] >= left &&
          spot.box[2] <= xEnd &&
          spot.box[1] >= top &&
          spot.box[3] <= height - bottom &&
          taken.every((t) => !overlaps(spot.box, t)),
      );
      if (fit === undefined) return [];
      taken.push(fit.box);
      return [{ key: `${p.g}${String(p.d.year)}${name ? "name" : ""}`, name, text, ...fit }];
    });
  });

  function point(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const box = e.currentTarget.getBoundingClientRect();
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    let best: { i: number; d: number } | undefined;
    years.forEach((d, i) => {
      for (const g of GROUPS) {
        const dist = Math.hypot(at(d, g)[0] - px, at(d, g)[1] - py);
        if (dist < 24 && (best === undefined || dist < best.d)) best = { i, d: dist };
      }
    });
    here = true;
    active = best?.i;
  }
  function key(e: KeyboardEvent) {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (step === 0) return;
    e.preventDefault();
    here = true;
    active = Math.max(0, Math.min(years.length - 1, (active ?? years.length) + step));
  }
  function leave() {
    here = false;
    active = undefined;
  }
  const shown = $derived(active === undefined ? undefined : years[active]);
  // The tooltip hangs off the big banks' point.
  const tip = $derived(shown === undefined ? undefined : at(shown, "large"));
</script>

<div bind:clientWidth={width} class="font-chart relative">
  <svg
    {width}
    {height}
    role="slider"
    aria-valuemin={0}
    aria-valuemax={years.length - 1}
    aria-valuenow={active ?? years.length - 1}
    aria-valuetext={String(years[active ?? years.length - 1]?.year ?? "")}
    aria-label="Delinquency rate against charge-off rate, year by year; left and right arrow keys step through the years"
    class="block touch-none outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
    tabindex="0"
    onpointermove={point}
    onpointerleave={leave}
    onkeydown={key}
    onblur={leave}
  >
    <g font-size={11} fill={ink.secondary} class="tabular-nums">
      {#each y.ticks(6) as t (t)}
        <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
        <text x={left - 6} y={y(t) + 4} text-anchor="end">{t}%</text>
      {/each}
      <line x1={left} x2={left} y1={top} y2={height - bottom} stroke={ink.axis} />
      {#each x.ticks(width < 500 ? 5 : 10) as t (t)}
        <text x={x(t)} y={height - bottom + 16} text-anchor="middle">{t}%</text>
      {/each}
      <text x={xEnd} y={height - 4} text-anchor="end"
        >delinquent: share of loans 30+ days past due or not accruing →</text
      >
      <text x={left + 6} y={top + 14}>↑ charged off: net losses, annual rate</text>
    </g>
    {#each GROUPS as g (g)}
      {@const path = years
        .map((d, i) => `${i === 0 ? "M" : "L"}${at(d, g)[0].toFixed(1)},${at(d, g)[1].toFixed(1)}`)
        .join("")}
      <!-- Edged in black, as yellow is faint on the page. -->
      <path d={path} fill="none" stroke={ink.primary} stroke-width={3.25} stroke-linejoin="round" />
      <path d={path} fill="none" stroke={COLORS[g]} stroke-width={2} stroke-linejoin="round" />
    {/each}
    {#each arrows as a (a.key)}
      <path
        d="M-4.5,-4L4,0L-4.5,4Z"
        transform="translate({a.x.toFixed(1)} {a.y.toFixed(1)}) rotate({a.angle.toFixed(0)})"
        fill={COLORS[a.g]}
        stroke={ink.primary}
        stroke-width={0.75}
      />
    {/each}
    {#each GROUPS as g (g)}
      {#each years as d (d.year)}
        <circle
          cx={at(d, g)[0]}
          cy={at(d, g)[1]}
          r={shown === d ? 5.5 : d === years.at(-1) ? 4 : 2.75}
          fill={COLORS[g]}
          stroke={ink.primary}
          stroke-width={shown === d ? 1.5 : 0.75}
        />
      {/each}
    {/each}
    <g font-size={10.5} fill={ink.tinted} class="tabular-nums">
      {#each labels as l (l.key)}
        <text
          x={l.x}
          y={l.y}
          text-anchor={l.anchor}
          font-size={l.name ? 11.5 : undefined}
          font-weight={l.name ? 600 : undefined}
          fill={l.name ? ink.primary : undefined}
          paint-order="stroke"
          stroke={ink.surface}
          stroke-width={3}>{l.text}</text
        >
      {/each}
    </g>
  </svg>
  {#if here && shown !== undefined && tip !== undefined}
    <Tip x={tip[0]} y={tip[1]} {width} {height}>
      <Readout year={shown} />
    </Tip>
  {/if}
</div>
