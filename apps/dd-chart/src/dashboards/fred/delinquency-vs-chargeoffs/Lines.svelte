<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { GROUPS, type Year } from "./load";
  import YearSlider from "./YearSlider.svelte";

  // The same years against time: one panel per rate, each on its own scale, sharing the years.
  let { years, active = $bindable() }: { years: readonly Year[]; active: Year | undefined } =
    $props();

  let width = $state(0);
  const panel = 170;
  const gap = 48;
  const [top, bottom, left, right] = [30, 24, 40, 14];
  const height = top + 2 * panel + gap + bottom;
  const xEnd = $derived(Math.max(left + 1, width - right));
  const x = $derived(
    scaleLinear()
      .domain([years[0]?.year ?? 0, years.at(-1)?.year ?? 1])
      .range([left, xEnd])
      .clamp(true),
  );
  const panels = $derived(
    (["delinquency", "chargeOff"] as const).map((rate, k) => {
      const values = years.flatMap((d) => GROUPS.map((g) => d[g.key][rate]));
      const y0 = top + k * (panel + gap);
      const y = scaleLinear()
        .domain([Math.min(0, ...values), Math.ceil(Math.max(...values))])
        .range([y0 + panel, y0]);
      return {
        rate,
        title: rate === "chargeOff" ? "Charged off, annual rate" : "Delinquent",
        y0,
        y,
      };
    }),
  );

  const nearest = (px: number) => years[Math.round(x.invert(px)) - (years[0]?.year ?? 0)];
  const tip = (d: Year) => [x(d.year), top + panel + gap / 2] as const;
</script>

<YearSlider
  {years}
  bind:active
  bind:width
  {height}
  label="Delinquency and charge-off rates by year for both groups"
  {nearest}
  {tip}
>
  {#each panels as { rate, title, y0, y } (rate)}
    <text x={0} y={y0 - 16} class="axis-title">{title}</text>
    {#each y.ticks(3) as t (t)}
      <line x1={left} x2={xEnd} y1={y(t)} y2={y(t)} stroke={t === 0 ? ink.axis : ink.hairline} />
      <text x={left - 6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}%</text>
    {/each}
    {#each GROUPS as g (g.key)}
      <polyline
        points={years.map((d) => `${String(x(d.year))},${String(y(d[g.key][rate]))}`).join(" ")}
        fill="none"
        stroke={g.color}
        stroke-width={2}
        stroke-linejoin="round"
      />
      {#if active !== undefined}
        <circle cx={x(active.year)} cy={y(active[g.key][rate])} r={4} fill={g.color} />
      {/if}
    {/each}
  {/each}
  {#each x.ticks(width < 400 ? 4 : 7) as t (t)}
    <text x={x(t)} y={height - 6} text-anchor="middle" class="tick">{t}</text>
  {/each}
  {#if active !== undefined}
    <line
      x1={x(active.year)}
      x2={x(active.year)}
      y1={top}
      y2={height - bottom}
      stroke={ink.mixed}
    />
  {/if}
</YearSlider>
