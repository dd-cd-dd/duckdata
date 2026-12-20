<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { COLORS, GROUPS, type Rates, type Year } from "./load";
  import Tip from "../Tip.svelte";
  import Readout from "./Readout.svelte";

  // The same years against time: one panel per rate, each on its own scale, sharing the years.
  let { years, active = $bindable() }: { years: readonly Year[]; active: number | undefined } =
    $props();

  let width = $state(0);
  let here = $state(false);
  const panel = 170;
  const gap = 30;
  const [top, bottom, left, right] = [18, 22, 40, 12];
  const height = top + 2 * panel + gap + bottom;
  const PANELS: readonly { rate: keyof Rates; title: string }[] = [
    { rate: "delinquency", title: "Delinquent" },
    { rate: "chargeOff", title: "Charged off" },
  ];
  const xEnd = $derived(Math.max(left + 1, width - right));
  const x = $derived(
    scaleLinear()
      .domain([years[0]?.year ?? 0, years.at(-1)?.year ?? 1])
      .range([left, xEnd]),
  );
  const ys = $derived(
    PANELS.map((p, k) => {
      const values = years.flatMap((d) => GROUPS.map((g) => d[g][p.rate]));
      const y0 = top + k * (panel + gap);
      return scaleLinear()
        .domain([
          Math.min(0, Math.floor(Math.min(...values) * 4) / 4),
          Math.ceil(Math.max(...values)),
        ])
        .range([y0 + panel, y0]);
    }),
  );

  function point(e: PointerEvent) {
    if (!(e.currentTarget instanceof Element)) return;
    const t = x.invert(e.clientX - e.currentTarget.getBoundingClientRect().left);
    here = true;
    active = years.reduce(
      (best, d, i) => (Math.abs(d.year - t) < Math.abs((years[best]?.year ?? 0) - t) ? i : best),
      0,
    );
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
    aria-label="Delinquency and charge-off rates by year for both groups; left and right arrow keys step through the years"
    class="block touch-none outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
    tabindex="0"
    onpointermove={point}
    onpointerleave={leave}
    onkeydown={key}
    onblur={leave}
  >
    {#each PANELS as p, k (p.rate)}
      {@const y = ys[k]}
      {#if y !== undefined}
        <g font-size={11} fill={ink.secondary} class="tabular-nums">
          <text x={left} y={top + k * (panel + gap) - 6} fill={ink.primary} font-weight={600}
            >{p.title}</text
          >
          {#each y.ticks(4) as t (t)}
            <line
              x1={left}
              x2={xEnd}
              y1={y(t)}
              y2={y(t)}
              stroke={t === 0 ? ink.axis : ink.hairline}
            />
            <text x={left - 6} y={y(t) + 4} text-anchor="end">{t}%</text>
          {/each}
        </g>
        {#each GROUPS as g (g)}
          {@const path = years
            .map(
              (d, i) =>
                `${i === 0 ? "M" : "L"}${x(d.year).toFixed(1)},${y(d[g][p.rate]).toFixed(1)}`,
            )
            .join("")}
          <!-- Edged in black, as yellow is faint on the page. -->
          <path
            d={path}
            fill="none"
            stroke={ink.primary}
            stroke-width={3.25}
            stroke-linejoin="round"
          />
          <path d={path} fill="none" stroke={COLORS[g]} stroke-width={2} stroke-linejoin="round" />
        {/each}
        {#if shown !== undefined}
          {#each GROUPS as g (g)}
            <circle
              cx={x(shown.year)}
              cy={y(shown[g][p.rate])}
              r={4}
              fill={COLORS[g]}
              stroke={ink.primary}
            />
          {/each}
        {/if}
      {/if}
    {/each}
    <g font-size={11} fill={ink.secondary} class="tabular-nums">
      {#each x.ticks(width < 400 ? 4 : 7) as t (t)}
        <text x={x(t)} y={height - 6} text-anchor="middle">{t}</text>
      {/each}
    </g>
    {#if shown !== undefined}
      <line
        x1={x(shown.year)}
        x2={x(shown.year)}
        y1={top}
        y2={height - bottom}
        stroke={ink.mixed}
      />
    {/if}
  </svg>
  {#if here && shown !== undefined}
    <Tip x={x(shown.year)} y={top + panel} {width} {height}>
      <Readout year={shown} />
    </Tip>
  {/if}
</div>
