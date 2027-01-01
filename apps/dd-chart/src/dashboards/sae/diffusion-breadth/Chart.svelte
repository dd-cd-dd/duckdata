<script lang="ts">
  import { ink, palette } from "../../../palette";
  import type { Month, Span, Universe } from "../data";
  import { formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { along, diverging, pointing, stepping } from "../ui";
  import { formatIndex, type Diffusion } from "./model";

  let { data }: { data: Diffusion } = $props();

  const SPANS: readonly Span[] = [12, 6, 3, 1];
  const LINES: readonly { universe: Universe; name: string; colour: string }[] = [
    { universe: "states", name: "States", colour: ink.primary },
    { universe: "msas", name: "Metros", colour: palette.categorical[0] },
  ];
  const strip = diverging(50);
  const ROW = 15;
  const M = { top: 34, right: 60, bottom: 24, left: 30 } as const;
  let width = $state(0);
  const lineH = $derived(width < 640 ? 200 : 260);
  const stripTop = $derived(lineH + 44);
  const stripH = SPANS.length * ROW;
  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const step = $derived(plotW / Math.max(1, data.latest.t));
  const y = (index: number): number => lineH * (1 - index / 100);
  const line = (u: Universe): string =>
    `M${data.months.map((m) => `${String(m.t * step)},${String(y(m.index[u][12]))}`).join("L")}`;
  // The end labels are pushed apart, as the two lines can end together.
  const metrosOver = $derived(data.latest.index.msas[12] > data.latest.index.states[12]);

  let hovered = $state.raw<Month>();
  const move = (x: number) => {
    const t = Math.round((x - M.left) / step);
    hovered = data.months[Math.max(0, Math.min(data.latest.t, t))];
  };
  const preliminary = (m: Month): string => (m.preliminary ? " (preliminary)" : "");
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      height={M.top + stripTop + stripH + M.bottom}
      role="slider"
      tabindex="0"
      aria-label="Diffusion index of nonfarm jobs across states and metros, {data.months[0]
        ?.year} to {data.latest.year}: left and right move between months, Esc leaves"
      aria-valuemin={0}
      aria-valuemax={data.latest.t}
      aria-valuenow={(hovered ?? data.latest).t}
      aria-valuetext={hovered &&
        `${formatMonth(hovered, true)}: states ${formatIndex(hovered.index.states[12])}, metros ${formatIndex(hovered.index.msas[12])}`}
      class="block touch-pan-y outline-none select-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(move, () => (hovered = undefined))}
      {...stepping(
        () => hovered,
        (x) => (x === 0 ? undefined : along(data.months, hovered, x)),
        (to) => (hovered = to),
      )}
    >
      <defs>
        <clipPath id="sae-diffusion-below">
          <rect y={y(50)} width={plotW} height={lineH / 2} />
        </clipPath>
      </defs>
      <text x="0" y="12" class="axis-title"
        >12-month diffusion index, to {formatMonth(data.latest)}{preliminary(data.latest)}</text
      >
      <g transform="translate({M.left},{M.top})">
        {#each [0, 25, 50, 75, 100] as t (t)}
          <line x2={plotW} y1={y(t)} y2={y(t)} stroke={t === 50 ? ink.axis : ink.hairline} />
          <text x={-6} y={y(t)} dy="0.32em" text-anchor="end" class="tick">{t}</text>
        {/each}
        <path
          d="{line('states')}V{y(50)}H0Z"
          fill={ink.axis}
          fill-opacity={0.5}
          clip-path="url(#sae-diffusion-below)"
        />
        {#each LINES.toReversed() as { universe, name, colour } (universe)}
          {@const end = data.latest.index[universe][12]}
          <path
            d={line(universe)}
            fill="none"
            stroke={colour}
            stroke-width="2"
            stroke-linejoin="round"
          />
          <text
            x={plotW + 6}
            y={y(end) + ((universe === "msas") === metrosOver ? -6 : 6)}
            dy="0.32em"
            class="mark-label"
            fill={ink.primary}>{name} {Math.round(end)}</text
          >
        {/each}

        <g transform="translate(0,{stripTop})">
          <text x={-M.left} y={-9} class="axis-title">States index, by months compared</text>
          <rect
            class="on-white"
            x={-step / 2 - 1}
            y={-1}
            width={data.months.length * step + 2}
            height={stripH}
            fill={ink.surface}
          />
          {#each SPANS as span, s (span)}
            {#each data.months as m (m.t)}
              <rect
                x={(m.t - 0.5) * step}
                y={s * ROW}
                width={step + 0.4}
                height={ROW - 2}
                fill={strip(m.index.states[span] - 50)}
              />
            {/each}
            <text x={plotW + 6} y={s * ROW + ROW / 2 - 1} dy="0.32em" class="tick">{span} mo.</text>
          {/each}
          {#each data.months.filter((m) => m.month === 1 && m.year % (width < 640 ? 10 : 5) === 0) as m (m.t)}
            <text x={m.t * step} y={stripH + 16} text-anchor="middle" class="tick">{m.year}</text>
          {/each}
        </g>

        {#if hovered}
          <line
            x1={hovered.t * step}
            x2={hovered.t * step}
            y2={lineH}
            stroke={ink.primary}
            stroke-opacity={0.5}
          />
          <line
            class="on-white"
            x1={hovered.t * step}
            x2={hovered.t * step}
            y1={stripTop - 1}
            y2={stripTop + stripH - 1}
            stroke={ink.primary}
          />
          {#each LINES as { universe, colour } (universe)}
            <circle cx={hovered.t * step} cy={y(hovered.index[universe][12])} r={4} fill={colour} />
          {/each}
        {/if}
      </g>
    </svg>

    {#if hovered}
      <Tip
        x={M.left + hovered.t * step}
        gap={14}
        top={M.top + 4}
        title="{formatMonth(hovered, true)}{preliminary(hovered)}"
      >
        <table class="mt-1 tabular-nums">
          <thead>
            <tr class="text-secondary">
              <th class="pr-3 text-left font-normal">Over</th>
              {#each LINES as { universe, name } (universe)}
                <th class="pl-3 text-right font-normal">{name}</th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each SPANS as span (span)}
              <tr class={span === 12 ? "font-semibold" : ""}>
                <td class="pr-3">{span} {span === 1 ? "month" : "months"}</td>
                {#each LINES as { universe } (universe)}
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
