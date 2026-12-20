<script lang="ts">
  // A ridgeline of spikes: one row per year, one spike per exact rate, its height the share of that
  // year's 30-year loans at it, all rows on one rate axis and one share scale. Under each row a bar
  // spans the middle half of the year's rates, with a dot at the median.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatPercent, ordinal } from "../format";
  import { FOCUS } from "../ui";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import {
    HIGH,
    KIND_LABEL,
    LOW,
    formatRate,
    formatShare,
    kindOf,
    type Kind,
    type Spread,
  } from "./load";

  let {
    years,
    spreads,
    reading,
  }: {
    years: readonly number[];
    spreads: ReadonlyMap<number, Spread>;
    reading: number | undefined;
  } = $props();

  const PAINT: Readonly<Record<Kind, string>> = {
    eighth: palette.categorical[0],
    under: palette.categorical[1],
    other: ink.axis,
  };
  // Drawn under first, so the two named kinds sit on top of the residue.
  const ORDER: readonly Kind[] = ["other", "eighth", "under"];

  let width = $state(0);
  const narrow = $derived(width < 640);
  const pad = { left: 40, right: 16, top: 70, bottom: 30 };
  const STEP = 56;
  /** A spike of this share is TALL px high; the tallest in the data (13.2%, 2021) is just under it. */
  const TOP_SHARE = 0.14;
  const TALL = 76;
  /** The share the height key shows. */
  const SCALE = 0.1;
  const inner = $derived(Math.max(0, width - pad.left - pad.right));
  const height = $derived(pad.top + Math.max(0, years.length - 1) * STEP + pad.bottom);
  const x = $derived(scaleLinear().domain([LOW, HIGH]).range([0, inner]));
  const h = scaleLinear().domain([0, TOP_SHARE]).range([0, TALL]);
  const base = (i: number): number => pad.top + i * STEP;
  const ticks = Array.from(
    { length: Math.floor((HIGH - 2000) / 1000) + 1 },
    (_, i) => 2000 + i * 1000,
  );

  /** Each read year's spikes as one path per kind, in local coordinates (baseline at 0). */
  const paths = $derived(
    new Map(
      [...spreads].map(([year, s]) => {
        const d: Record<Kind, string> = { eighth: "", under: "", other: "" };
        for (const c of s.counts) {
          if (c.milli < LOW || c.milli > HIGH) continue;
          d[kindOf(c.milli)] += `M${x(c.milli).toFixed(1)},0V${(-h(c.loans / s.loans)).toFixed(1)}`;
        }
        return [year, d];
      }),
    ),
  );

  /** The spike under the pointer or the keys: a row and a rate, and where the pointer is. */
  let active = $state<{ readonly row: number; readonly milli: number; readonly y?: number }>();
  const shown = $derived.by(() => {
    if (active === undefined) return undefined;
    const s = spreads.get(years[active.row] ?? 0);
    if (s === undefined) return undefined;
    const milli = active.milli;
    const loans = s.counts.find((c) => c.milli === milli)?.loans ?? 0;
    const rank = s.counts.filter((c) => c.loans > loans).length + 1;
    return { s, milli, loans, rank, row: active.row, y: active.y ?? base(active.row) - 20 };
  });

  /** The tallest spike within 6 px of the pointer, about half an eighth, in the row it is over. */
  function pick(px: number, py: number) {
    const row = Math.min(years.length - 1, Math.max(0, Math.ceil((py - pad.top - 6) / STEP)));
    const s = spreads.get(years[row] ?? 0);
    if (s === undefined) return undefined;
    const [lo, hi] = [x.invert(px - pad.left - 6), x.invert(px - pad.left + 6)];
    let best: { milli: number; loans: number } | undefined;
    for (const c of s.counts)
      if (c.milli >= lo && c.milli <= hi && (best === undefined || c.loans > best.loans)) best = c;
    return best === undefined ? undefined : { row, milli: best.milli, y: py };
  }

  function onkeydown(ev: KeyboardEvent) {
    const loaded = years.flatMap((y, i) => (spreads.has(y) ? [i] : []));
    const first = loaded.at(-1);
    if (first === undefined) return;
    const now = active ?? { row: first, milli: spreads.get(years[first] ?? 0)?.mode.milli ?? 6000 };
    const moves: Partial<Record<string, { row: number; milli: number }>> = {
      ArrowLeft: { row: now.row, milli: Math.max(LOW, Math.ceil(now.milli / 125) * 125 - 125) },
      ArrowRight: { row: now.row, milli: Math.min(HIGH, Math.floor(now.milli / 125) * 125 + 125) },
      ArrowUp: { row: loaded.findLast((i) => i < now.row) ?? now.row, milli: now.milli },
      ArrowDown: { row: loaded.find((i) => i > now.row) ?? now.row, milli: now.milli },
    };
    const next = moves[ev.key];
    if (next === undefined) return;
    ev.preventDefault();
    active = next;
  }

  const readout = $derived(
    shown === undefined
      ? "No rate picked"
      : `${formatRate(shown.milli)} in ${String(shown.s.year)}: ${formatCount(shown.loans)} loans, ${formatShare(shown.loans / shown.s.loans)} of the year`,
  );
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      aria-roledescription="ridgeline chart"
      aria-valuemin={LOW / 1000}
      aria-valuemax={HIGH / 1000}
      aria-valuenow={(shown?.milli ?? LOW) / 1000}
      aria-valuetext={readout}
      tabindex="0"
      aria-label="Distribution of 30-year mortgage interest rates by year. Left and right arrows step by an eighth of a point, up and down change the year."
      class={FOCUS}
      onpointermove={(ev) => {
        const r = ev.currentTarget.getBoundingClientRect();
        active = pick(ev.clientX - r.left, ev.clientY - r.top);
      }}
      onpointerleave={() => (active = undefined)}
      {onkeydown}
      onblur={() => (active = undefined)}
    >
      <!-- Whole-point gridlines through every row, labelled at the foot. -->
      {#each ticks as t (t)}
        <line
          x1={pad.left + x(t)}
          x2={pad.left + x(t)}
          y1={pad.top - TALL}
          y2={height - pad.bottom + 4}
          stroke={ink.hairline}
        />
        <text
          x={pad.left + x(t)}
          y={height - 10}
          text-anchor="middle"
          font-size="11"
          fill={ink.secondary}>{t / 1000}%</text
        >
      {/each}
      {#if shown !== undefined}
        <line
          x1={pad.left + x(shown.milli)}
          x2={pad.left + x(shown.milli)}
          y1={pad.top - TALL}
          y2={height - pad.bottom + 4}
          stroke={ink.mixed}
          stroke-dasharray="2 3"
        />
      {/if}
      {#each years as year, i (year)}
        {@const s = spreads.get(year)}
        {@const d = paths.get(year)}
        <g transform="translate({pad.left},{base(i)})">
          <text x={-8} y={0} text-anchor="end" font-size="12" fill={ink.primary}>{year}</text>
          <line x1={0} x2={inner} y1={0.5} y2={0.5} stroke={ink.axis} />
          {#if s !== undefined && d !== undefined}
            {#each ORDER as kind (kind)}
              {#if kind === "under"}
                <!-- A black edge: the colour is nearly as light as the page. -->
                <path
                  d={d[kind]}
                  stroke={ink.primary}
                  stroke-width={narrow ? 2.5 : 3.5}
                  fill="none"
                />
              {/if}
              <path d={d[kind]} stroke={PAINT[kind]} stroke-width={narrow ? 1.25 : 2} fill="none" />
            {/each}
            {#if shown?.row === i}
              <line
                x1={x(shown.milli)}
                x2={x(shown.milli)}
                y1={0}
                y2={-Math.max(3, h(shown.loans / s.loans))}
                stroke={ink.primary}
                stroke-width="2.5"
              />
            {/if}
          {:else if reading === year}
            <text x={inner / 2} y={-6} text-anchor="middle" font-size="11" fill={ink.secondary}
              >Reading {year}…</text
            >
          {/if}
        </g>
      {/each}
      <!-- The middle half and median of each year, over every row's spikes so none hides them. -->
      {#each years as year, i (year)}
        {@const s = spreads.get(year)}
        {#if s !== undefined}
          <g transform="translate({pad.left},{base(i) + 7})">
            <line
              x1={x(s.q1)}
              x2={x(s.q3)}
              stroke={ink.tinted}
              stroke-width="3"
              stroke-linecap="round"
            />
            <circle
              cx={x(s.median)}
              r={3.5}
              fill={ink.light}
              stroke={ink.primary}
              stroke-width="1.5"
            />
          </g>
        {/if}
      {/each}
      <!-- The measure of a spike's height, in the empty corner above the first row's low rates. -->
      <g transform="translate({pad.left + 10},{pad.top})">
        <line y2={-h(SCALE)} stroke={ink.secondary} stroke-width="2" />
        <line x1={-3} x2={3} y1={-h(SCALE)} y2={-h(SCALE)} stroke={ink.secondary} />
        <text x={6} y={-h(SCALE) + 4} font-size="11" fill={ink.secondary}
          >{formatPercent(SCALE)} of a year's loans</text
        >
      </g>
    </svg>
    {#if shown !== undefined}
      {@const kind = kindOf(shown.milli)}
      <Tip
        {...beside(pad.left + x(shown.milli), width)}
        top={Math.max(0, shown.y - 50)}
        title="{formatRate(shown.milli)} in {shown.s.year}"
        sub={KIND_LABEL[kind]}
        facts={[
          { label: "Loans at this rate", value: formatCount(shown.loans) },
          {
            label: "Share of the year",
            value: formatShare(shown.loans / shown.s.loans),
            strong: true,
          },
          { label: "Rank in the year", value: shown.loans === 0 ? "none" : ordinal(shown.rank) },
          { label: "Year's median", value: formatRate(shown.s.median) },
        ]}
      />
    {/if}
  {/if}
</div>
