<script lang="ts">
  // One series drawn once per year-end vintage, in two panels on one time axis. Above, each line
  // is the whole history as it was published at the end of that year, ending where that vintage's
  // data ended; below, the same lines as their difference from today's value of the same date, so
  // today is the zero rule and a restated past is a line held off it. The vintages are in
  // date order, and no axis shows it, so they take the sequential scale, the later the darker. The
  // oldest and today's are drawn thicker.
  import { scaleLinear, scaleUtc } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import Tip from "../Tip.svelte";
  import type { History, Point } from "./load";
  import {
    formatChange,
    formatDay,
    formatTick,
    formatValue,
    toDate,
    year,
    type Shift,
  } from "./model";

  let { history, moves }: { history: History; moves: readonly Shift[] } = $props();

  const rungs = $derived(history.rungs);
  const last = $derived(rungs.length - 1);
  const today = $derived(rungs.at(-1) ?? rungs[0]);
  // The thin lines start where the scale has 2:1 on the page; the oldest is paler, as it has an edge.
  const color = (i: number): string =>
    palette.sequential.continuous(i === last ? 1.25 : i === 0 ? 0.25 : 0.45 + (0.8 * i) / last);
  /** The years between first, then the oldest, then today's, so the two thick lines sit on top. */
  const order = $derived(
    [...rungs.keys()].sort(
      (a, b) => (a === 0 ? 1 : a === last ? 2 : 0) - (b === 0 ? 1 : b === last ? 2 : 0),
    ),
  );

  let width = $state(0);
  const pad = { left: 56, right: 12, top: 20 };
  const LEVEL_H = 200;
  /**
   * The difference panel always spans at least ±10%, so corrections of a percent or two read as
   * small beside a restatement of a quarter or more, whichever series is shown.
   */
  const FLOOR = 0.1;
  const GAP_TOP = LEVEL_H + 44;
  const GAP_H = 170;
  const height = pad.top + GAP_TOP + GAP_H + 26;
  const inner = $derived(Math.max(0, width - pad.left - pad.right));

  const days = $derived(
    [...new Set(rungs.flatMap((r) => r.points.map((p) => p.day)))].sort((a, b) => a - b),
  );
  const x = $derived(
    scaleUtc()
      .domain([toDate(days[0] ?? 0), toDate(days.at(-1) ?? 0)])
      .range([0, inner]),
  );
  const xTicks = $derived(x.ticks(Math.max(2, Math.floor(inner / 80))));
  const values = $derived(rungs.flatMap((r) => r.points.map((p) => p.value)));
  const y = $derived(
    scaleLinear()
      .domain([Math.min(0, ...values), Math.max(...values)])
      .nice()
      .range([LEVEL_H, 0]),
  );
  const changes = $derived(moves.flatMap((m) => m.changes.map((c) => c.value)));
  const g = $derived(
    scaleLinear()
      .domain([Math.min(-FLOOR, ...changes), Math.max(FLOOR, ...changes)])
      .nice()
      .range([GAP_H, 0]),
  );
  /** Each rung's index in `rungs` to its changes; today's is the zero rule over its own dates. */
  const gapsOf = $derived(new Map(moves.map((m) => [m.rung.day, m.changes])));

  const path = (points: readonly Point[], scale: (v: number) => number): string =>
    points
      .map(
        (p, i) =>
          `${i === 0 ? "M" : "L"}${x(toDate(p.day)).toFixed(1)},${scale(p.value).toFixed(1)}`,
      )
      .join("");

  let active = $state(-1);
  let pointer = $state<{ x: number; y: number }>();
  const shown = $derived(days[active]);
  const readout = $derived.by(() => {
    if (shown === undefined) return [];
    const now = today.points.find((p) => p.day === shown)?.value;
    return rungs
      .flatMap((r, i) => {
        const value = r.points.find((p) => p.day === shown)?.value;
        return value === undefined
          ? []
          : [
              {
                i,
                rung: r,
                value,
                change: now === undefined || now === 0 ? undefined : value / now - 1,
              },
            ];
      })
      .toReversed();
  });

  function nearest(px: number): number {
    const t = x.invert(px).getTime() / 86_400_000;
    let [lo, hi] = [0, days.length - 1];
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if ((days[mid] ?? 0) < t) lo = mid + 1;
      else hi = mid;
    }
    const prev = days[lo - 1];
    return prev !== undefined && t - prev < (days[lo] ?? 0) - t ? lo - 1 : lo;
  }

  const between = $derived(
    last >= 2
      ? `the end of ${String(year(rungs[1]?.day ?? 0))}${last >= 3 ? ` to ${String(year(rungs[last - 1]?.day ?? 0))}` : ""}`
      : "",
  );
</script>

<div class="font-chart space-y-2">
  <ul class="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-secondary">
    <li class="flex items-center gap-1.5">
      <span class="inline-block h-1 w-4 border-y border-ink" style:background-color={color(0)}
      ></span>
      as published at the end of {year(rungs[0].day)}
    </li>
    {#if between !== ""}
      <li class="flex items-center gap-1.5">
        <span
          class="inline-block h-1 w-10"
          style:background="linear-gradient(to right, {rungs
            .slice(1, -1)
            .map((_, i) => color(i + 1))
            .concat(last === 2 ? color(1) : [])
            .join(', ')})"
        ></span>
        {between}, darker as they near today
      </li>
    {/if}
    <li class="flex items-center gap-1.5">
      <span class="inline-block h-[3px] w-4" style:background-color={color(last)}></span>
      today, as published {formatDay(today.day)}
    </li>
  </ul>
  <div
    bind:clientWidth={width}
    class="relative outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink"
  >
    {#if width > 0}
      <svg
        {width}
        {height}
        role="img"
        aria-label="{history.title}, as published at the end of each year since {year(
          rungs[0].day,
        )}, and each year's difference from today's values"
        onpointermove={(ev) => {
          const r = ev.currentTarget.getBoundingClientRect();
          const px = ev.clientX - r.left - pad.left;
          active = px < 0 || px > inner ? -1 : nearest(px);
          pointer = { x: ev.clientX - r.left, y: ev.clientY - r.top };
        }}
        onpointerleave={() => {
          active = -1;
          pointer = undefined;
        }}
      >
        <g transform="translate({pad.left},{pad.top})">
          <text x="0" y="-8" font-size="11" fill={ink.secondary}>{history.units}</text>
          {#each y.ticks(4) as v (v)}
            <line
              x1="0"
              x2={inner}
              y1={y(v)}
              y2={y(v)}
              stroke={v === 0 ? ink.axis : ink.hairline}
            />
            <text x="-6" y={y(v)} dy="0.32em" text-anchor="end" font-size="11" fill={ink.secondary}
              >{formatTick(v)}</text
            >
          {/each}
          {#each order as i (rungs[i]?.day)}
            {#if i === 0 && last > 0}
              <!-- The oldest is edged in black, as the palest of them. -->
              <path
                d={path(rungs[0].points, y)}
                fill="none"
                stroke={ink.primary}
                stroke-width="3.25"
                stroke-linejoin="round"
              />
            {/if}
            <path
              d={path(rungs[i]?.points ?? [], y)}
              fill="none"
              stroke={color(i)}
              stroke-width={i === last ? 2.5 : i === 0 ? 2 : 1.25}
              stroke-linejoin="round"
            />
          {/each}

          <g transform="translate(0,{GAP_TOP})">
            <text x="0" y="-8" font-size="11" fill={ink.secondary}
              >Difference from today's value</text
            >
            {#each g.ticks(4) as v (v)}
              <line x1="0" x2={inner} y1={g(v)} y2={g(v)} stroke={ink.hairline} />
              <text
                x="-6"
                y={g(v)}
                dy="0.32em"
                text-anchor="end"
                font-size="11"
                fill={ink.secondary}>{v === 0 ? "0" : formatChange(v)}</text
              >
            {/each}
            {#each xTicks as t (t.getTime())}
              <text x={x(t)} y={GAP_H + 16} text-anchor="middle" font-size="11" fill={ink.secondary}
                >{t.getUTCFullYear()}</text
              >
            {/each}
            {#each order as i (rungs[i]?.day)}
              {@const rung = rungs[i] ?? today}
              {@const pts =
                i === last
                  ? today.points.map((p) => ({ day: p.day, value: 0 }))
                  : (gapsOf.get(rung.day) ?? [])}
              {#if i === 0 && last > 0}
                <path
                  d={path(pts, g)}
                  fill="none"
                  stroke={ink.primary}
                  stroke-width="3.25"
                  stroke-linejoin="round"
                />
              {/if}
              <path
                d={path(pts, g)}
                fill="none"
                stroke={color(i)}
                stroke-width={i === last ? 2.5 : i === 0 ? 2 : 1.25}
                stroke-linejoin="round"
              />
            {/each}
          </g>

          {#if shown !== undefined}
            {@const sx = x(toDate(shown))}
            <line
              x1={sx}
              x2={sx}
              y1="0"
              y2={GAP_TOP + GAP_H}
              stroke={ink.primary}
              stroke-width="1"
              pointer-events="none"
            />
            {#each readout as r (r.rung.day)}
              <circle
                cx={sx}
                cy={y(r.value)}
                r="3"
                fill={color(r.i)}
                stroke={ink.primary}
                stroke-width="0.75"
                pointer-events="none"
              />
              {#if r.change !== undefined}
                <circle
                  cx={sx}
                  cy={GAP_TOP + g(r.change)}
                  r="3"
                  fill={color(r.i)}
                  stroke={ink.primary}
                  stroke-width="0.75"
                  pointer-events="none"
                />
              {/if}
            {/each}
          {/if}
        </g>
      </svg>

      <input
        class="sr-only"
        type="range"
        min="0"
        max={days.length - 1}
        step="1"
        value={Math.max(0, active)}
        aria-label="Observation dates in order: arrow keys step through them"
        aria-valuetext={shown === undefined
          ? "no date"
          : `${formatDay(shown)}: ${readout.map((r) => `${r.i === last ? "today" : String(year(r.rung.day))} ${formatValue(r.value)}`).join(", ")}`}
        oninput={(ev) => {
          active = ev.currentTarget.valueAsNumber;
          pointer = undefined;
        }}
        onfocus={() => (active = active < 0 ? days.length - 1 : active)}
        onblur={() => (active = -1)}
      />

      {#if shown !== undefined}
        <Tip
          x={pointer?.x ?? pad.left + x(toDate(shown))}
          y={pointer?.y ?? pad.top}
          {width}
          {height}
        >
          <p class="font-semibold">{formatDay(shown)}</p>
          <p class="text-secondary">as published at the end of</p>
          <dl
            class="mt-1 grid grid-cols-[auto_1fr_auto] items-center gap-x-2 gap-y-0.5 tabular-nums"
          >
            {#each readout as r (r.rung.day)}
              <dt class="flex items-center gap-1.5 text-secondary">
                <span
                  class={[
                    "inline-block w-3",
                    r.i === last ? "h-[3px]" : r.i === 0 ? "h-1 border-y border-ink" : "h-0.5",
                  ]}
                  style:background-color={color(r.i)}
                ></span>
                {r.i === last ? "today" : year(r.rung.day)}
              </dt>
              <dd class={["text-right", (r.i === last || r.i === 0) && "font-semibold"]}>
                {formatValue(r.value)}
              </dd>
              <dd class="text-right text-secondary">
                {r.change === undefined || r.i === last ? "" : formatChange(r.change)}
              </dd>
            {/each}
          </dl>
        </Tip>
      {/if}
    {/if}
  </div>
</div>
