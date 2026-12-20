<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import type { Month, Universe } from "../data";
  import { formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { SPANS, UNIVERSES, colourOf, formatIndex, formatYears, type Diffusion } from "./model";

  let { data }: { data: Diffusion } = $props();

  const LINE: Readonly<Record<Universe, string>> = {
    states: ink.primary,
    msas: palette.categorical[0],
  };
  const ROW = 13;
  const M = { top: 34, right: 62, bottom: 22, left: 34 } as const;
  let width = $state(0);
  const lineH = $derived(width < 640 ? 200 : 260);
  const stripTop = $derived(lineH + 34);
  const stripH = SPANS.length * ROW;
  const height = $derived(M.top + stripTop + stripH + M.bottom);
  const plotW = $derived(Math.max(0, width - M.left - M.right));

  const n = $derived(data.months.length);
  const xs = $derived(
    scaleLinear()
      .domain([0, n - 1])
      .range([0, plotW]),
  );
  const ys = $derived(scaleLinear().domain([0, 100]).range([lineH, 0]));
  const cellW = $derived(plotW / Math.max(1, n - 1));
  const tOf = (year: number): number => (year - (data.months[0]?.year ?? year)) * 12;
  const xTicks = $derived(
    [1995, 2000, 2005, 2010, 2015, 2020, 2025].filter((y) => width >= 640 || y % 10 === 0),
  );

  const line = (u: Universe): string =>
    data.months
      .map((m, i) => `${i === 0 ? "M" : "L"}${xs(m.t).toFixed(1)},${ys(m.index[u][12]).toFixed(1)}`)
      .join("");
  const area = $derived(
    `${line("states")}L${xs(n - 1).toFixed(1)},${ys(50).toFixed(1)}L0,${ys(50).toFixed(1)}Z`,
  );

  let hovered = $state<Month>();
  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (!box) return;
    const t = Math.round(xs.invert(e.clientX - box.left - M.left));
    hovered = data.months[Math.max(0, Math.min(n - 1, t))];
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="img"
      aria-label="Diffusion index of nonfarm jobs across states and metros, {data.months[0]
        ?.year} to {data.latest.year}"
      class="touch-none select-none"
      onpointermove={move}
      onpointerleave={() => (hovered = undefined)}
    >
      <defs>
        <clipPath id="sae-diffusion-below">
          <rect x={0} y={ys(50)} width={plotW} height={lineH - ys(50)} />
        </clipPath>
      </defs>
      <g transform="translate({M.left},{M.top})">
        {#each [0, 25, 50, 75, 100] as t (t)}
          <line
            x1={0}
            x2={plotW}
            y1={ys(t)}
            y2={ys(t)}
            stroke={t === 50 ? ink.axis : ink.hairline}
          />
          <text
            x={-6}
            y={ys(t)}
            dy="0.32em"
            text-anchor="end"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{t}</text
          >
        {/each}
        <path d={area} fill={ink.axis} clip-path="url(#sae-diffusion-below)" />
        <!-- The metros' blue is pale on the page, so it is edged in black. -->
        {#each [{ u: "msas", stroke: ink.primary, w: 3.5 }, { u: "msas", stroke: LINE.msas, w: 2 }, { u: "states", stroke: LINE.states, w: 2 }] as const as l (l.stroke + l.u)}
          <path
            d={line(l.u)}
            fill="none"
            stroke={l.stroke}
            stroke-width={l.w}
            stroke-linejoin="round"
          />
        {/each}
        {#each UNIVERSES as { universe, name } (universe)}
          <text
            x={plotW + 6}
            y={ys(data.latest.index[universe][12]) + (universe === "states" ? -6 : 6)}
            dy="0.32em"
            class="text-[11px]"
            fill={ink.primary}>{name}</text
          >
        {/each}

        {#each data.spells as s (s.from.t)}
          {@const x = xs((s.from.t + s.to.t) / 2)}
          <text
            {x}
            y={-20}
            text-anchor="middle"
            class="text-[11px] font-semibold tabular-nums"
            fill={ink.primary}>{formatYears(s)}</text
          >
          <text
            {x}
            y={-7}
            text-anchor="middle"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{s.below} months</text
          >
        {/each}

        <g transform="translate(0,{stripTop})">
          <text x={0} y={-7} class="text-[11px]" fill={ink.secondary}
            >States, compared with 12, 6, 3 and 1 months earlier</text
          >
          <rect
            class="on-white"
            x={-cellW / 2 - 1}
            y={-1}
            width={n * cellW + 2}
            height={stripH}
            fill={ink.surface}
          />
          {#each SPANS as span, s (span)}
            {#each data.months as m (m.t)}
              <rect
                x={xs(m.t) - cellW / 2}
                y={s * ROW}
                width={cellW + 0.4}
                height={ROW - 2}
                fill={colourOf(m.index.states[span])}
              />
            {/each}
            <text
              x={plotW + 6}
              y={s * ROW + ROW / 2 - 1}
              dy="0.32em"
              class="text-[11px]"
              fill={ink.secondary}>{span} mo.</text
            >
          {/each}
          {#each xTicks as y (y)}
            <text
              x={xs(tOf(y))}
              y={stripH + 16}
              text-anchor="middle"
              class="text-[11px] tabular-nums"
              fill={ink.secondary}>{y}</text
            >
          {/each}
        </g>

        {#if hovered}
          <line
            x1={xs(hovered.t)}
            x2={xs(hovered.t)}
            y1={0}
            y2={lineH}
            stroke={ink.primary}
            stroke-opacity={0.5}
          />
          <line
            class="on-white"
            x1={xs(hovered.t)}
            x2={xs(hovered.t)}
            y1={stripTop - 1}
            y2={stripTop + stripH - 1}
            stroke={ink.primary}
          />
          {#each UNIVERSES as { universe } (universe)}
            <circle
              cx={xs(hovered.t)}
              cy={ys(hovered.index[universe][12])}
              r={4}
              fill={LINE[universe]}
              stroke={ink.primary}
            />
          {/each}
        {/if}
      </g>
    </svg>

    {#if hovered}
      <Tip
        {...beside(M.left + xs(hovered.t), width, 14)}
        top={M.top + 4}
        title="{formatMonth(hovered, true)}{hovered.preliminary ? ' (preliminary)' : ''}"
      >
        <table class="mt-1 tabular-nums">
          <thead>
            <tr class="text-secondary">
              <th class="pr-3 text-left font-normal">Over</th>
              {#each UNIVERSES as { universe, name } (universe)}
                <th class="pl-3 text-right font-normal">{name}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each SPANS as span (span)}
              <tr class={span === 12 ? "font-semibold" : ""}>
                <td class="pr-3">{span} {span === 1 ? "month" : "months"}</td>
                {#each UNIVERSES as { universe } (universe)}
                  <td class="pl-3 text-right">{formatIndex(hovered.index[universe][span])}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </Tip>
    {/if}
  {/if}
</div>
