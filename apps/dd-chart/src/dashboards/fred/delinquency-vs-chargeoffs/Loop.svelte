<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { COLORS, GROUPS, type Group, type Year } from "./load";
  import Tip from "../Tip.svelte";
  import Readout from "./Readout.svelte";

  // Each group's years joined in order through (delinquency, charge-off), on one shared scale, so
  // the big banks' loop and the rest's are drawn to the same size. Arrowheads on the long segments
  // give the direction of travel, and the big banks' years that stand apart carry their labels.
  let { years, active = $bindable() }: { years: readonly Year[]; active: number | undefined } =
    $props();

  let width = $state(0);
  let here = $state(false);
  const height = 440;
  const [top, bottom, left, right] = [30, 46, 40, 16];
  const xEnd = $derived(Math.max(left + 1, width - right));
  const all = $derived(years.flatMap((y) => GROUPS.map((g) => y[g])));
  const x = $derived(
    scaleLinear()
      .domain([0, Math.ceil(Math.max(...all.map((r) => r.delinquency)) / 2) * 2])
      .range([left, xEnd]),
  );
  const y = $derived(
    scaleLinear()
      .domain([
        Math.min(0, Math.floor(Math.min(...all.map((r) => r.chargeOff)) * 4) / 4),
        Math.ceil(Math.max(...all.map((r) => r.chargeOff))),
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
   * The big banks' years that stand clear of the years either side, each label on the side of its
   * point that faces away from the loop's middle. The tooltip names the rest.
   */
  const labels = $derived.by(() => {
    const points = years.map((d) => ({ year: d.year, xy: at(d, "large") }));
    const apart = points.filter(({ xy: [px, py] }, i) =>
      [points[i - 1], points[i + 1]].every(
        (n) => n === undefined || Math.hypot(n.xy[0] - px, n.xy[1] - py) >= 50,
      ),
    );
    const mean = (k: 0 | 1) => apart.reduce((s, p) => s + p.xy[k], 0) / apart.length;
    const [mx, my] = [mean(0), mean(1)];
    return apart.map(({ year, xy: [px, py] }) => {
      const far = Math.hypot(px - mx, py - my) || 1;
      const [ux, uy] = [(px - mx) / far, (py - my) / far];
      return {
        year,
        x: px + ux * 10,
        y: py + uy * 16,
        anchor: ux > 0.4 ? "start" : ux < -0.4 ? "end" : "middle",
      };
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
    {#each y.ticks(3) as t (t)}
      <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
      <text x={left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}%</text>
    {/each}
    <line x1={left} x2={left} y1={top} y2={height - bottom} stroke={ink.axis} />
    {#each x.ticks(7) as t (t)}
      <text x={x(t)} y={height - bottom + 18} text-anchor="middle" class="tick">{t}%</text>
    {/each}
    <text x={(left + xEnd) / 2} y={height - 5} text-anchor="middle" class="axis-title"
      >{width < 500 ? "Delinquent" : "Delinquent: 30+ days past due or not accruing"}</text
    >
    <text x={0} y={14} class="axis-title">Charged off, annual rate</text>
    {#each GROUPS as g (g)}
      {@const path = years
        .map((d, i) => `${i === 0 ? "M" : "L"}${at(d, g)[0].toFixed(1)},${at(d, g)[1].toFixed(1)}`)
        .join("")}
      <path d={path} fill="none" stroke={COLORS[g]} stroke-width={2} stroke-linejoin="round" />
    {/each}
    {#each arrows as a (a.key)}
      <path
        d="M-4.5,-4L4,0L-4.5,4Z"
        transform="translate({a.x.toFixed(1)} {a.y.toFixed(1)}) rotate({a.angle.toFixed(0)})"
        fill={COLORS[a.g]}
      />
    {/each}
    {#each GROUPS as g (g)}
      {#each years as d (d.year)}
        <circle
          cx={at(d, g)[0]}
          cy={at(d, g)[1]}
          r={shown === d ? 5.5 : d === years.at(-1) ? 4 : 2.75}
          fill={COLORS[g]}
          stroke={shown === d ? ink.primary : "none"}
          stroke-width="1.5"
        />
      {/each}
    {/each}
    {#each labels as l (l.year)}
      <text x={l.x} y={l.y} dy="0.32em" text-anchor={l.anchor} class="mark-label" fill={ink.primary}
        >{l.year}</text
      >
    {/each}
  </svg>
  {#if here && shown !== undefined && tip !== undefined}
    <Tip x={tip[0]} y={tip[1]} {width} {height}>
      <Readout year={shown} />
    </Tip>
  {/if}
</div>
