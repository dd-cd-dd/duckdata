<script lang="ts">
  // Two views of the same months on the same rate scale: the mortgage rate against the policy rate
  // (a connected scatter, its dots coloured by date, which has no axis there), and both rates over
  // time. Pointing at either, or stepping with the arrow keys, picks out one month in both.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import Field from "../Field.svelte";
  import { formatMonth, formatPercent, formatSigned } from "../format";
  import { SWATCH } from "../neutral";
  import { pointing } from "../pointer";
  import StepSlider from "../StepSlider.svelte";
  import Tip from "../Tip.svelte";
  import type { Month } from "./load";

  let { months }: { months: readonly [Month, ...Month[]] } = $props();

  const first = $derived(months[0].month);
  const latest = $derived(months.at(-1) ?? months[0]);
  // In the scatter, time is colour: the later the darker, from where the ramp has 2:1 on white.
  const shade = (share: number) => palette.sequential.continuous(0.5 + 0.85 * share);
  const RAMP = [0, 0.25, 0.5, 0.75, 1].map(shade);
  const tint = $derived((m: Month) => shade((m.month - first) / (latest.month - first)));
  const INVERTED = palette.categorical[3];
  const LINES = [
    {
      name: "Fed funds",
      value: (m: Month) => m.funds,
      stroke: ink.mixed,
      weight: 1.5,
      label: ink.secondary,
    },
    {
      name: "Mortgage",
      value: (m: Month) => m.mortgage,
      stroke: ink.primary,
      weight: 2,
      label: ink.primary,
    },
  ];

  let width = $state(0);
  let height = $state(0);
  const GAP = 32;
  const pad = { left: 40, right: 14, top: 30, bottom: 44 };
  const wide = $derived(width >= 900);
  // Side by side, the scatter is square and the timeline shares its height, so a rate sits at the
  // same height in both; stacked, each takes the full width.
  const side = $derived(wide ? Math.min(560, Math.round(width * 0.44)) : Math.min(width, 600));
  const plot = $derived(Math.max(0, side - pad.left - pad.right));
  const lineH = $derived(wide ? plot : Math.min(280, plot * 0.6));
  /** The timeline's left and top edge. */
  const lineX = $derived(wide ? side + GAP : 0);
  const lineY = $derived(wide ? 0 : plot + pad.top + pad.bottom + GAP);
  // Right of the timeline's plot is room for the names of its lines.
  const lineW = $derived(Math.max(0, width - lineX - pad.left - 64));

  const rate = $derived(
    scaleLinear()
      .domain([0, Math.max(...months.flatMap((m) => [m.mortgage, m.funds]))])
      .nice(4),
  );
  const ticks = $derived(rate.ticks(4));
  const sx = $derived(rate.copy().range([0, plot]));
  const sy = $derived(rate.copy().range([plot, 0]));
  const ty = $derived(rate.copy().range([lineH, 0]));
  /** In years, so its ticks are whole ones. */
  const tx = $derived(
    scaleLinear()
      .domain([first / 12, latest.month / 12])
      .range([0, lineW]),
  );

  const at = (x: number, y: number): string => `${x.toFixed(1)},${y.toFixed(1)}`;
  const over = (value: (m: Month) => number, ms: readonly Month[] = months): string =>
    ms.map((m) => at(tx(m.month / 12), ty(value(m)))).join("L");
  /** The area between the mortgage rate and another. */
  const band = (other: (m: Month) => number): string =>
    `M${over((m) => m.mortgage)}L${over(other, months.toReversed())}Z`;
  const gap = (m: Month): string => `${formatSigned(m.mortgage - m.funds, 2)} points`;

  let active = $state(-1);
  let pointer = $state<{ x: number; y: number }>();
  const shown = $derived(months[active]);
  const ringed = $derived(shown ?? latest);

  function point(x: number, y: number) {
    const distance = (m: Month): number =>
      (wide ? x > lineX : y > lineY)
        ? Math.abs(lineX + pad.left + tx(m.month / 12) - x)
        : Math.hypot(pad.left + sx(m.funds) - x, pad.top + sy(m.mortgage) - y);
    let nearest = 24;
    active = -1;
    months.forEach((m, i) => {
      const d = distance(m);
      if (d < nearest) [active, nearest] = [i, d];
    });
    pointer = { x, y };
  }
  /** Without the pointer the tooltip sits at the month's dot. */
  function pick(i: number) {
    active = i;
    pointer = undefined;
  }
</script>

<div class="font-chart">
  <p class="mb-2 flex flex-wrap items-center gap-x-2 text-xs text-secondary">
    Dots, by month: {formatMonth(first)}
    <span
      class="{SWATCH} h-3 w-14 sm:w-40"
      style:background="linear-gradient(to right, {RAMP.join(', ')})"
      aria-hidden="true"
    ></span>
    {formatMonth(latest.month)}, ringed
  </p>
  <div
    bind:clientWidth={width}
    bind:clientHeight={height}
    class={[
      "relative flex outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink",
      !wide && "flex-col",
    ]}
    style:gap="{GAP}px"
    role="group"
    tabindex="-1"
    {...pointing(point, () => {
      pick(-1);
    })}
  >
    {#if width > 0}
      <svg
        width={side}
        height={plot + pad.top + pad.bottom}
        role="img"
        aria-label="30-year mortgage rate against the federal funds rate, month by month since {formatMonth(
          first,
        )}"
      >
        <g transform="translate({pad.left},{pad.top})">
          <text x={-pad.left} y="-16" class="axis-title">30-year mortgage rate</text>
          <text x={plot / 2} y={plot + 40} text-anchor="middle" class="axis-title"
            >Federal funds rate</text
          >
          {#each ticks as v (v)}
            <text x="-10" y={sy(v)} dy="0.32em" text-anchor="end" class="tick">{v}%</text>
            <text x={sx(v)} y={plot + 19} text-anchor="middle" class="tick">{v}%</text>
          {/each}
          <Field width={plot} height={plot}>
            <path d="M0,{plot}L{plot},{plot}L{plot},0Z" fill={INVERTED} fill-opacity="0.25" />
            <line y2={plot} stroke={ink.axis} />
            {#each ticks as v (v)}
              <line x2={plot} y1={sy(v)} y2={sy(v)} stroke={v === 0 ? ink.axis : ink.hairline} />
            {/each}
            <path
              d="M{months.map((m) => at(sx(m.funds), sy(m.mortgage))).join('L')}"
              fill="none"
              stroke={ink.axis}
              stroke-width="0.75"
            />
            {#each months as m (m.month)}
              <circle
                cx={sx(m.funds)}
                cy={sy(m.mortgage)}
                r="2.5"
                fill={tint(m)}
                stroke={ink.surface}
                stroke-width="0.5"
              />
            {/each}
            <circle
              cx={sx(ringed.funds)}
              cy={sy(ringed.mortgage)}
              r="5"
              fill={tint(ringed)}
              stroke={ink.primary}
              stroke-width="1.5"
            />
          </Field>
        </g>
      </svg>

      <svg
        width={width - lineX}
        height={lineH + pad.top + pad.bottom}
        role="img"
        aria-label="30-year mortgage rate and federal funds rate over time"
      >
        <g transform="translate({pad.left},{pad.top})">
          <text x={-pad.left} y="-16" class="axis-title">Both rates</text>
          {#each ticks as v (v)}
            <text x="-10" y={ty(v)} dy="0.32em" text-anchor="end" class="tick">{v}%</text>
          {/each}
          {#each tx.ticks(Math.min(6, lineW / 45)) as t (t)}
            <text x={tx(t)} y={lineH + 19} text-anchor="middle" class="tick">{t}</text>
          {/each}
          {#each LINES as { name, value, label } (name)}
            <text x={lineW + 10} y={ty(value(latest))} dy="0.32em" class="mark-label" fill={label}
              >{name}</text
            >
          {/each}
          <Field width={lineW} height={lineH}>
            {#each ticks as v (v)}
              <line x2={lineW} y1={ty(v)} y2={ty(v)} stroke={v === 0 ? ink.axis : ink.hairline} />
            {/each}
            <path d={band((m) => m.funds)} fill={ink.track} />
            <path d={band((m) => Math.max(m.mortgage, m.funds))} fill={INVERTED} />
            {#if shown}
              {@const x = tx(shown.month / 12)}
              <line x1={x} x2={x} y2={lineH} stroke={ink.primary} />
            {/if}
            {#each LINES as { name, value, stroke, weight } (name)}
              <path
                d="M{over(value)}"
                fill="none"
                {stroke}
                stroke-width={weight}
                stroke-linejoin="round"
              />
              {#if shown}
                <circle
                  cx={tx(shown.month / 12)}
                  cy={ty(value(shown))}
                  r="4"
                  fill={stroke}
                  stroke={ink.surface}
                  stroke-width="2"
                />
              {/if}
            {/each}
          </Field>
        </g>
      </svg>

      <StepSlider
        {active}
        count={months.length}
        label="Months in date order: arrow keys step through them"
        text={shown
          ? `${formatMonth(shown.month)}: mortgage ${formatPercent(shown.mortgage)}, federal funds ${formatPercent(shown.funds)}, gap ${gap(shown)}`
          : "no month"}
        {pick}
      />

      {#if shown}
        <Tip
          x={pointer?.x ?? pad.left + sx(shown.funds)}
          y={pointer?.y ?? pad.top + sy(shown.mortgage)}
          {width}
          {height}
        >
          <p class="flex items-center gap-1.5 font-semibold">
            <span class="inline-block size-2.5 rounded-full" style:background-color={tint(shown)}
            ></span>
            {formatMonth(shown.month)}
          </p>
          <dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 tabular-nums">
            <dt class="text-secondary">30-year mortgage</dt>
            <dd class="text-right">{formatPercent(shown.mortgage)}</dd>
            <dt class="text-secondary">Federal funds</dt>
            <dd class="text-right">{formatPercent(shown.funds)}</dd>
            <dt class="font-semibold">Gap</dt>
            <dd class="text-right font-semibold whitespace-nowrap">{gap(shown)}</dd>
          </dl>
        </Tip>
      {/if}
    {/if}
  </div>
</div>
