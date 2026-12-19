<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatCount } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import type { NycIndustries } from "./model";

  // The city's total nonfarm jobs since 1950, with the two years the scatter compares marked.
  let { data }: { data: NycIndustries } = $props();

  const M = { top: 18, right: 12, bottom: 20, left: 34 } as const;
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
  const marks = $derived(data.totals.filter((t) => t.year === data.first || t.year === data.last));
  let hovered = $state<{ readonly year: number; readonly jobs: number }>();
  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (!box) return;
    const year = Math.round(xs.invert(e.clientX - box.left - M.left));
    hovered = data.totals.find((t) => t.year === Math.max(start, Math.min(data.last, year)));
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      height={M.top + H + M.bottom}
      role="img"
      aria-label="New York City total nonfarm jobs, {start} to {data.last}"
      class="touch-none select-none"
      onpointermove={move}
      onpointerleave={() => (hovered = undefined)}
    >
      <g transform="translate({M.left},{M.top})">
        {#each ys.ticks(4) as t (t)}
          <line
            x1={0}
            x2={plotW}
            y1={ys(t)}
            y2={ys(t)}
            stroke={t === 0 ? ink.axis : ink.hairline}
          />
          <text
            x={-5}
            y={ys(t)}
            dy="0.32em"
            text-anchor="end"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{formatCompact(t)}</text
          >
        {/each}
        {#each [start, 1970, 1990, 2010, data.last].filter((y, i, all) => all.indexOf(y) === i && (y === start || y === data.last || (y - start >= 12 && data.last - y >= 12))) as y (y)}
          <text
            x={xs(y)}
            y={H + 15}
            text-anchor={y === start ? "start" : y === data.last ? "end" : "middle"}
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{y}</text
          >
        {/each}
        <path d={path} fill="none" stroke={ink.primary} stroke-width={2} stroke-linejoin="round" />
        {#each marks as m (m.year)}
          <circle
            cx={xs(m.year)}
            cy={ys(m.jobs)}
            r={4}
            fill={ink.primary}
            stroke={ink.surface}
            stroke-width={2}
          />
          <text
            x={xs(m.year)}
            y={ys(m.jobs) - 8}
            text-anchor={m.year === data.last ? "end" : "middle"}
            class="text-[11px] tabular-nums"
            fill={ink.primary}>{formatCompact(m.jobs)}</text
          >
        {/each}
        {#if hovered}
          <line x1={xs(hovered.year)} x2={xs(hovered.year)} y1={0} y2={H} stroke={ink.axis} />
          <circle cx={xs(hovered.year)} cy={ys(hovered.jobs)} r={3.5} fill={ink.primary} />
        {/if}
      </g>
    </svg>
    {#if hovered}
      <Tip
        {...beside(M.left + xs(hovered.year), width, 10)}
        top={0}
        title="{hovered.year}: {formatCount(hovered.jobs)} jobs"
      />
    {/if}
  {/if}
</div>
