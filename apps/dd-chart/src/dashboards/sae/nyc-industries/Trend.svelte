<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatCount } from "../format";
  import Tip from "../Tip.svelte";
  import { along, pointing, stepping } from "../ui";
  import type { NycIndustries } from "./model";

  // The city's total nonfarm jobs since 1950.
  let { data }: { data: NycIndustries } = $props();

  const M = { top: 8, right: 12, bottom: 22, left: 28 } as const;
  const H = 120;
  let width = $state(0);
  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const start = $derived(data.totals[0]?.year ?? data.first);
  const xs = $derived(scaleLinear().domain([start, data.last]).range([0, plotW]));
  const top = $derived(Math.max(...data.totals.map((t) => t.jobs)));
  const ys = $derived(scaleLinear().domain([0, top]).nice(4).range([H, 0]));
  const path = $derived(
    data.totals
      .map((t, i) => `${i === 0 ? "M" : "L"}${xs(t.year).toFixed(1)},${ys(t.jobs).toFixed(1)}`)
      .join(""),
  );
  let hovered = $state.raw<{ readonly year: number; readonly jobs: number }>();
  function move(x: number) {
    const year = Math.round(xs.invert(x - M.left));
    hovered = data.totals.find((t) => t.year === Math.max(start, Math.min(data.last, year)));
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      height={M.top + H + M.bottom}
      role="slider"
      tabindex="0"
      aria-label="New York City total nonfarm jobs, {start} to {data.last}: left and right move between years, Esc leaves"
      aria-valuemin={start}
      aria-valuemax={data.last}
      aria-valuenow={hovered?.year ?? data.last}
      aria-valuetext={hovered && `${String(hovered.year)}: ${formatCount(hovered.jobs)} jobs`}
      class="block touch-pan-y outline-none select-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(move, () => (hovered = undefined))}
      {...stepping(
        () => hovered,
        (x) => (x === 0 ? undefined : along(data.totals, hovered, x)),
        (to) => (hovered = to),
      )}
    >
      <g transform="translate({M.left},{M.top})">
        {#each ys.ticks(3) as t (t)}
          <line
            x1={0}
            x2={plotW}
            y1={ys(t)}
            y2={ys(t)}
            stroke={t === 0 ? ink.axis : ink.hairline}
          />
          <text x={-5} y={ys(t)} dy="0.32em" text-anchor="end" class="tick">{formatCompact(t)}</text
          >
        {/each}
        {#each xs.ticks(4) as y (y)}
          <text x={xs(y)} y={H + 18} text-anchor="middle" class="tick">{y}</text>
        {/each}
        <path d={path} fill="none" stroke={ink.primary} stroke-width={2} stroke-linejoin="round" />
        {#if hovered}
          <line x1={xs(hovered.year)} x2={xs(hovered.year)} y1={0} y2={H} stroke={ink.axis} />
          <circle cx={xs(hovered.year)} cy={ys(hovered.jobs)} r={3.5} fill={ink.primary} />
        {/if}
      </g>
    </svg>
    {#if hovered}
      <Tip
        x={M.left + xs(hovered.year)}
        gap={10}
        top={0}
        title="{hovered.year}: {formatCount(hovered.jobs)} jobs"
      />
    {/if}
  {/if}
</div>
