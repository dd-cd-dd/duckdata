<script lang="ts">
  // Two views of the same months on the same rate scale: the mortgage rate against the policy rate
  // (a connected scatter, its dots coloured by date, which has no axis there), and both rates over time. Hovering either,
  // or stepping with the arrow keys, picks out one month in both.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatMonth, formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import type { Month } from "./load";
  import { formatGap, gap, year } from "./model";

  let { months }: { months: readonly [Month, ...Month[]] } = $props();

  // In the scatter, time is colour: the later the darker.
  const RAMP = [0.25, 0.5, 0.75, 1, 1.25].map(palette.sequential.continuous);
  const first = $derived(months[0].month);
  const latest = $derived(months.at(-1) ?? months[0]);
  const last = $derived(latest.month);
  const tint = $derived(
    scaleLinear<string>()
      .domain(RAMP.map((_, i) => first + ((last - first) * i) / (RAMP.length - 1)))
      .range(RAMP),
  );
  const INVERTED = palette.categorical[5];

  let width = $state(0);
  let height = $state(0);
  let panels = $state<HTMLDivElement>();
  const wide = $derived(width >= 900);
  const GAP = 32;
  const pad = { left: 40, right: 14, top: 30, bottom: 44 };
  // The timeline has no axis titles, so below the scatter it needs no room for them.
  const linePad = $derived(wide ? pad : { ...pad, top: 8, bottom: 24 });
  // Side by side, the scatter is square and the timeline shares its height, so a rate sits at the
  // same height in both; stacked, each takes the full width.
  const side = $derived(wide ? Math.min(560, Math.round(width * 0.44)) : Math.min(width, 600));
  const plot = $derived(Math.max(0, side - pad.left - pad.right));
  const lineW = $derived(wide ? width - side - GAP : width);
  const lineH = $derived(wide ? plot : Math.min(280, plot * 0.6));
  const lineInner = $derived(Math.max(0, lineW - pad.left - 108));

  const top = $derived(
    Math.ceil(Math.max(...months.map((m) => Math.max(m.mortgage, m.funds))) / 5) * 5,
  );
  const ticks = $derived(Array.from({ length: top / 5 + 1 }, (_, i) => i * 5));
  const sx = $derived(scaleLinear().domain([0, top]).range([0, plot]));
  const sy = $derived(scaleLinear().domain([0, top]).range([plot, 0]));
  const tx = $derived(scaleLinear().domain([first, last]).range([0, lineInner]));
  const ty = $derived(scaleLinear().domain([0, top]).range([lineH, 0]));
  // Every ten years, or twenty where those would touch.
  const years = $derived.by(() => {
    const step = lineInner < 280 ? 20 : 10;
    const from = Math.ceil(first / 12 / step);
    return Array.from(
      { length: Math.floor(last / 12 / step) - from + 1 },
      (_, i) => (from + i) * step,
    );
  });

  const segments = $derived(
    months.slice(1).map((m, i) => {
      const p = months[i] ?? m;
      return {
        key: m.month,
        x1: sx(p.funds),
        y1: sy(p.mortgage),
        x2: sx(m.funds),
        y2: sy(m.mortgage),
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
</script>

<div
  bind:clientWidth={width}
  bind:clientHeight={height}
  class="font-chart relative outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink"
>
  <p class="mb-2 flex flex-wrap items-center gap-x-2 text-xs text-secondary">
    Colour is the month: {year(first)}
    <span
      class="h-3 w-28 sm:w-40"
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
            <text x="-9" y={sy(v)} dy="0.32em" text-anchor="end" class="tick">{v}%</text>
            <text x={sx(v)} y={plot + 17} text-anchor="middle" class="tick">{v}%</text>
          {/each}
          <text x={-pad.left} y="-16" class="axis-title">30-year mortgage rate</text>
          <text x={plot / 2} y={plot + 40} text-anchor="middle" class="axis-title"
            >Federal funds rate</text
          >
          <g>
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
            <line x1="0" y1={plot} x2={plot} y2="0" stroke={ink.axis} stroke-width="1" />
            {#each segments as s (s.key)}
              <line x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke={ink.axis} stroke-width="0.75" />
            {/each}
            {#each months as m (m.month)}
              <circle
                cx={sx(m.funds)}
                cy={sy(m.mortgage)}
                r="2.5"
                fill={tint(m.month)}
                stroke={ink.surface}
                stroke-width="0.5"
              />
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
        height={lineH + linePad.top + linePad.bottom}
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
        <g transform="translate({pad.left},{linePad.top})">
          {#each ticks as v (v)}
            <text x="-9" y={ty(v)} dy="0.32em" text-anchor="end" class="tick">{v}%</text>
          {/each}
          {#each years as t (t)}
            <text x={tx(t * 12)} y={lineH + 17} text-anchor="middle" class="tick">{t}</text>
          {/each}
          <text
            x={lineInner + 8}
            y={ty(latest.mortgage)}
            dy="0.32em"
            class="mark-label"
            fill={ink.primary}>30-year mortgage</text
          >
          <text
            x={lineInner + 8}
            y={ty(latest.funds)}
            dy="0.32em"
            class="mark-label"
            fill={ink.secondary}>Fed funds</text
          >
          <g>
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
            <path
              d={line((m) => m.funds)}
              fill="none"
              stroke={ink.mixed}
              stroke-width="1.5"
              stroke-linejoin="round"
            />
            <path
              d={line((m) => m.mortgage)}
              fill="none"
              stroke={ink.primary}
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
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="2"
                pointer-events="none"
              />
              <circle
                cx={tx(shown.month)}
                cy={ty(shown.funds)}
                r="3.5"
                fill={ink.mixed}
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
            class="inline-block size-2.5 rounded-full"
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
