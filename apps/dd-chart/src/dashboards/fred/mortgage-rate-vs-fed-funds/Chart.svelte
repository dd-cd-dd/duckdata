<script lang="ts">
  // Two views of the same months on the same rate scale: the mortgage rate against the policy rate
  // (a connected scatter, its trail coloured by date), and both rates over time. Hovering either,
  // or stepping with the arrow keys, picks out one month in both.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatMonth, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import type { Month } from "./load";
  import { formatGap, formatRuns, formatYears, gap, year, type Summary } from "./model";

  let { months, summary }: { months: readonly Month[]; summary: Summary } = $props();

  // Time is colour: the older the darker, from where the ramp clears black.
  const RAMP = [3.6, 4.88, 6.16, 7.44, 8.72, 10].map(palette.sequential.continuous);
  const first = $derived(summary.first.month);
  const last = $derived(summary.last.month);
  const tint = $derived(
    scaleLinear<string>()
      .domain(RAMP.map((_, i) => first + ((last - first) * i) / (RAMP.length - 1)))
      .range(RAMP),
  );
  const INVERTED = palette.categorical[6];

  /** How far the black field runs past the plot, so the dots at zero stay whole. */
  const EDGE = 4;

  let width = $state(0);
  let height = $state(0);
  let panels = $state<HTMLDivElement>();
  const wide = $derived(width >= 900);
  const GAP = 32;
  const pad = { left: 40, right: 14, top: 10, bottom: 34 };
  // Side by side, the scatter is square and the timeline shares its height, so a rate sits at the
  // same height in both; stacked, each takes the full width.
  const side = $derived(wide ? Math.min(560, Math.round(width * 0.44)) : Math.min(width, 600));
  const plot = $derived(Math.max(0, side - pad.left - pad.right));
  const lineW = $derived(wide ? width - side - GAP : width);
  const lineH = $derived(wide ? plot : Math.min(280, plot * 0.6));
  const lineInner = $derived(Math.max(0, lineW - pad.left - 120));

  const top = $derived(
    Math.ceil(Math.max(...months.map((m) => Math.max(m.mortgage, m.funds))) / 5) * 5,
  );
  const ticks = $derived(Array.from({ length: top / 5 + 1 }, (_, i) => i * 5));
  const sx = $derived(scaleLinear().domain([0, top]).range([0, plot]));
  const sy = $derived(scaleLinear().domain([0, top]).range([plot, 0]));
  const tx = $derived(scaleLinear().domain([first, last]).range([0, lineInner]));
  const ty = $derived(scaleLinear().domain([0, top]).range([lineH, 0]));
  const decades = $derived(
    Array.from(
      { length: Math.floor(last / 120) - Math.ceil(first / 120) + 1 },
      (_, i) => (Math.ceil(first / 120) + i) * 120,
    ),
  );

  const segments = $derived(
    months.slice(1).map((m, i) => {
      const p = months[i] ?? m;
      return {
        key: m.month,
        x1: sx(p.funds),
        y1: sy(p.mortgage),
        x2: sx(m.funds),
        y2: sy(m.mortgage),
        stroke: tint(m.month),
      };
    }),
  );
  const line = (pick: (m: Month) => number): string =>
    months
      .map((m, i) => `${i === 0 ? "M" : "L"}${tx(m.month).toFixed(1)},${ty(pick(m)).toFixed(1)}`)
      .join("");
  const band = (upper: (m: Month) => number, lower: (m: Month) => number): string =>
    `${line(upper)}${months
      .toReversed()
      .map((m) => `L${tx(m.month).toFixed(1)},${ty(lower(m)).toFixed(1)}`)
      .join("")}Z`;
  const above = $derived(
    band(
      (m) => m.mortgage,
      (m) => Math.min(m.mortgage, m.funds),
    ),
  );
  const below = $derived(
    band(
      (m) => Math.max(m.mortgage, m.funds),
      (m) => m.mortgage,
    ),
  );
  const fitEnd = $derived(Math.max(...months.map((m) => m.funds)));
  // Name the runs the reader should find: each inverted run under its middle month, inside the pink
  // corner; the zero-rate runs together, under the column they stack at the left edge.
  const runs = $derived([
    ...summary.invertedRuns.map((run) => {
      const mid = run.months.toSorted((a, b) => a.funds - b.funds)[run.months.length >> 1];
      return {
        text: formatYears(run),
        x: sx(mid?.funds ?? 0) + 6,
        y: sy(mid?.mortgage ?? 0) + 22,
        anchor: "start" as const,
      };
    }),
    ...(summary.zeroLow === undefined
      ? []
      : [
          {
            text: `policy near zero, ${formatRuns(summary.zeroRuns)}`,
            x: sx(0) + 4,
            y: sy(summary.zeroLow.mortgage) + 16,
            anchor: "start" as const,
          },
        ]),
  ]);

  let active = $state<number>(-1);
  let pointer = $state<{ x: number; y: number; panel: "scatter" | "line" }>();
  const shown = $derived(months[active]);

  function nearestScatter(x: number, y: number): number {
    let [best, dist] = [-1, 24 ** 2];
    months.forEach((m, i) => {
      const d = (sx(m.funds) - x) ** 2 + (sy(m.mortgage) - y) ** 2;
      if (d < dist) [best, dist] = [i, d];
    });
    return best;
  }
  function nearestTime(x: number): number {
    const t = Math.round(tx.invert(x));
    if (t < first || t > last) return -1;
    let [best, dist] = [-1, Infinity];
    months.forEach((m, i) => {
      const d = Math.abs(m.month - t);
      if (d < dist) [best, dist] = [i, d];
    });
    return best;
  }

  const LABEL = {
    "font-size": 11,
    "paint-order": "stroke",
    stroke: ink.surface,
    "stroke-width": 3,
    "stroke-linejoin": "round",
  } as const;
</script>

<div
  bind:clientWidth={width}
  bind:clientHeight={height}
  class="font-chart relative outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink"
>
  <p class="mb-2 flex flex-wrap items-center gap-x-2 text-xs text-secondary">
    Colour is the month: {year(first)}
    <span
      class="h-3 w-40 border border-ink"
      style:background="linear-gradient(to right, {RAMP.join(', ')})"
      aria-hidden="true"
    ></span>
    {year(last)}
  </p>
  {#if width > 0}
    <div
      bind:this={panels}
      class={["flex", wide ? "flex-row items-start" : "flex-col"]}
      style:gap="{GAP}px"
    >
      <svg
        width={side}
        height={plot + pad.top + pad.bottom}
        role="img"
        aria-label="30-year mortgage rate against the federal funds rate, month by month since {formatMonth(
          first,
        )}"
        onpointermove={(ev) => {
          const r = ev.currentTarget.getBoundingClientRect();
          const [x, y] = [ev.clientX - r.left, ev.clientY - r.top];
          active = nearestScatter(x - pad.left, y - pad.top);
          pointer = { x, y, panel: "scatter" };
        }}
        onpointerleave={() => {
          active = -1;
          pointer = undefined;
        }}
      >
        <g transform="translate({pad.left},{pad.top})">
          {#each ticks as v (v)}
            <text x="-9" y={sy(v)} dy="0.32em" text-anchor="end" font-size="11" fill={ink.secondary}
              >{v}%</text
            >
            <text x={sx(v)} y={plot + 17} text-anchor="middle" font-size="11" fill={ink.secondary}
              >{v}%</text
            >
          {/each}
          <text x={plot} y={plot + 31} text-anchor="end" font-size="11" fill={ink.secondary}
            >federal funds rate →</text
          >
          <g class="on-black">
            <rect
              x={-EDGE}
              y={-EDGE}
              width={plot + 2 * EDGE}
              height={plot + 2 * EDGE}
              fill={ink.surface}
            />
            <path d="M0,{plot}L{plot},{plot}L{plot},0Z" fill={INVERTED} fill-opacity="0.25" />
            <line x1="0" x2="0" y1="0" y2={plot} stroke={ink.axis} />
            {#each ticks as v (v)}
              <line
                x1="0"
                x2={plot}
                y1={sy(v)}
                y2={sy(v)}
                stroke={v === 0 ? ink.axis : ink.hairline}
              />
            {/each}
            <text x="4" y="4" dy="0.71em" {...LABEL} fill={ink.secondary}
              >↑ 30-year mortgage rate</text
            >
            <line x1="0" y1={plot} x2={plot} y2="0" stroke={ink.axis} stroke-width="1" />
            <text
              transform="translate({sx(top * 0.25)},{sy(top * 0.25)}) rotate(-45)"
              dy="-5"
              text-anchor="middle"
              {...LABEL}
              fill={ink.secondary}>equal rates</text
            >
            <text x={plot - 6} y={plot - 8} text-anchor="end" {...LABEL} fill={ink.secondary}
              >mortgage below the Fed's rate</text
            >
            {#each segments as s (s.key)}
              <line
                x1={s.x1}
                y1={s.y1}
                x2={s.x2}
                y2={s.y2}
                stroke={s.stroke}
                stroke-width="1"
                stroke-opacity="0.35"
              />
            {/each}
            <line
              x1={sx(0)}
              y1={sy(summary.intercept)}
              x2={sx(fitEnd)}
              y2={sy(summary.intercept + summary.slope * fitEnd)}
              stroke={ink.primary}
              stroke-width="1.5"
              stroke-dasharray="5 4"
            />
            {#each months as m (m.month)}
              <circle cx={sx(m.funds)} cy={sy(m.mortgage)} r="2.25" fill={tint(m.month)} />
            {/each}
            <text
              x={sx(fitEnd)}
              y={sy(summary.intercept + summary.slope * fitEnd)}
              dy="-8"
              text-anchor="end"
              {...LABEL}
              fill={ink.primary}>fitted line, slope {summary.slope.toFixed(2)}</text
            >
            {#each runs as run (run.text)}
              <text
                x={run.x}
                y={run.y}
                text-anchor={run.anchor}
                {...LABEL}
                font-weight="600"
                fill={ink.primary}>{run.text}</text
              >
            {/each}
            {#if shown}
              <circle
                cx={sx(shown.funds)}
                cy={sy(shown.mortgage)}
                r="5"
                fill={tint(shown.month)}
                stroke={ink.primary}
                stroke-width="1.5"
                pointer-events="none"
              />
            {/if}
          </g>
        </g>
      </svg>

      <svg
        width={lineW}
        height={lineH + pad.top + pad.bottom}
        role="img"
        aria-label="30-year mortgage rate and federal funds rate over time"
        onpointermove={(ev) => {
          const r = ev.currentTarget.getBoundingClientRect();
          const [x, y] = [ev.clientX - r.left, ev.clientY - r.top];
          active = nearestTime(x - pad.left);
          pointer = { x, y, panel: "line" };
        }}
        onpointerleave={() => {
          active = -1;
          pointer = undefined;
        }}
      >
        <defs>
          <linearGradient
            id="fred-mortgage-time"
            gradientUnits="userSpaceOnUse"
            x1="0"
            x2={lineInner}
            y1="0"
            y2="0"
          >
            {#each RAMP as c, i (c)}
              <stop offset={i / (RAMP.length - 1)} stop-color={c} />
            {/each}
          </linearGradient>
        </defs>
        <g transform="translate({pad.left},{pad.top})">
          {#each ticks as v (v)}
            <text x="-9" y={ty(v)} dy="0.32em" text-anchor="end" font-size="11" fill={ink.secondary}
              >{v}%</text
            >
          {/each}
          {#each decades as m (m)}
            <text x={tx(m)} y={lineH + 17} text-anchor="middle" font-size="11" fill={ink.secondary}
              >{m / 12}</text
            >
          {/each}
          <text
            x={lineInner + 8}
            y={ty(summary.last.mortgage)}
            dy="0.32em"
            font-size="11"
            fill={ink.primary}>30-year mortgage</text
          >
          <text
            x={lineInner + 8}
            y={ty(summary.last.funds)}
            dy="0.32em"
            font-size="11"
            fill={ink.secondary}>Fed funds</text
          >
          <g class="on-black">
            <rect
              x={-EDGE}
              y={-EDGE}
              width={lineInner + 2 * EDGE}
              height={lineH + 2 * EDGE}
              fill={ink.surface}
            />
            {#each ticks as v (v)}
              <line
                x1="0"
                x2={lineInner}
                y1={ty(v)}
                y2={ty(v)}
                stroke={v === 0 ? ink.axis : ink.hairline}
              />
            {/each}
            <path d={above} fill={ink.track} />
            <path d={below} fill={INVERTED} />
            {#each summary.inverted as m (m.month)}
              <line
                x1={tx(m.month)}
                x2={tx(m.month)}
                y1={lineH - 7}
                y2={lineH}
                stroke={INVERTED}
                stroke-width="1.5"
              />
            {/each}
            <path
              d={line((m) => m.funds)}
              fill="none"
              stroke={ink.secondary}
              stroke-width="1.25"
              stroke-linejoin="round"
            />
            <path
              d={line((m) => m.mortgage)}
              fill="none"
              stroke="url(#fred-mortgage-time)"
              stroke-width="2"
              stroke-linejoin="round"
            />
            {#if shown}
              <line
                x1={tx(shown.month)}
                x2={tx(shown.month)}
                y1="0"
                y2={lineH}
                stroke={ink.primary}
                stroke-width="1"
                pointer-events="none"
              />
              <circle
                cx={tx(shown.month)}
                cy={ty(shown.mortgage)}
                r="4"
                fill={tint(shown.month)}
                stroke={ink.surface}
                stroke-width="2"
                pointer-events="none"
              />
              <circle
                cx={tx(shown.month)}
                cy={ty(shown.funds)}
                r="3.5"
                fill={ink.secondary}
                stroke={ink.surface}
                stroke-width="2"
                pointer-events="none"
              />
            {/if}
          </g>
        </g>
      </svg>
    </div>

    <input
      class="sr-only"
      type="range"
      min="0"
      max={months.length - 1}
      step="1"
      value={Math.max(0, active)}
      aria-label="Months in date order: arrow keys step through them"
      aria-valuetext={shown
        ? `${formatMonth(shown.month)}: mortgage ${formatPercent(shown.mortgage)}, federal funds ${formatPercent(shown.funds)}, gap ${formatGap(gap(shown))}`
        : "no month"}
      oninput={(ev) => {
        active = ev.currentTarget.valueAsNumber;
        pointer = undefined;
      }}
      onfocus={() => (active = active < 0 ? months.length - 1 : active)}
      onblur={() => (active = -1)}
    />

    {#if shown}
      {@const ox = wide ? side + GAP : 0}
      {@const oy = (panels?.offsetTop ?? 0) + (wide ? 0 : plot + pad.top + pad.bottom + GAP)}
      {@const x =
        pointer?.panel === "line" ? ox + pointer.x : (pointer?.x ?? pad.left + sx(shown.funds))}
      {@const y =
        pointer?.panel === "line"
          ? oy + pointer.y
          : (panels?.offsetTop ?? 0) + (pointer?.y ?? pad.top + sy(shown.mortgage))}
      <Tip {x} {y} {width} {height}>
        <p class="flex items-center gap-1.5 font-semibold">
          <span
            class="inline-block size-2.5 rounded-full border border-ink"
            style:background-color={tint(shown.month)}
          ></span>
          {formatMonth(shown.month)}
        </p>
        <dl class="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 tabular-nums">
          <dt class="text-secondary">30-year mortgage</dt>
          <dd class="text-right">{formatPercent(shown.mortgage)}</dd>
          <dt class="text-secondary">Federal funds</dt>
          <dd class="text-right">{formatPercent(shown.funds)}</dd>
          <dt class="font-semibold">Gap</dt>
          <dd class="text-right font-semibold whitespace-nowrap">{formatGap(gap(shown))}</dd>
        </dl>
        {#if gap(shown) < 0}
          <p class="mt-1 text-secondary">A mortgage cost less than the Fed's overnight rate.</p>
        {/if}
      </Tip>
    {/if}
  {/if}
</div>
