<script lang="ts">
  // One series drawn once per year-end vintage, in two panels on one time axis: its values above, and
  // below their difference from the latest value of the same date, so a restated past is a line held
  // off zero. No axis shows the vintages' own order, so they take the sequential scale.
  import { scaleLinear, scaleUtc } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatCompact, formatCount, formatSigned } from "../format";
  import { pointing } from "../pointer";
  import Tip from "../Tip.svelte";
  import { formatChange, formatDay, year, type History, type Point, type Rung } from "./load";

  let { history }: { history: History } = $props();
  const { oldest, between, latest } = $derived(history);
  /** The two thick lines last, so they sit on top. */
  const drawn = $derived([...between, oldest, latest]);

  // The thin lines start where the scale has 2:1 on the background; the oldest, thicker, is paler.
  const color = (rung: Rung): string =>
    palette.sequential.continuous(
      rung === latest
        ? 1.25
        : rung === oldest
          ? 0.25
          : 0.45 + (0.8 * (rung.t - oldest.t)) / (latest.t - oldest.t),
    );
  const name = (rung: Rung): string => (rung === latest ? "latest" : `end ${String(year(rung.t))}`);

  let width = $state(0);
  const pad = { left: 56, right: 12, top: 30 };
  const LEVEL_H = 200;
  const GAP_TOP = LEVEL_H + 54;
  const GAP_BOTTOM = GAP_TOP + 170;
  const height = pad.top + GAP_BOTTOM + 26;
  const inner = $derived(Math.max(0, width - pad.left - pad.right));

  const days = $derived(
    [...new Set(drawn.flatMap((r) => r.points.map((p) => p.t)))].sort((a, b) => a - b),
  );
  const x = $derived(
    scaleUtc()
      .domain([days[0] ?? 0, days.at(-1) ?? 0])
      .range([0, inner]),
  );
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(...drawn.flatMap((r) => r.points.map((p) => p.value)))])
      .nice()
      .range([LEVEL_H, 0]),
  );
  const changes = $derived(drawn.flatMap((r) => r.changes.map((c) => c.value)));
  // At least ±10%, so that corrections of a percent or two look small whichever series is shown.
  const gap = $derived(
    scaleLinear()
      .domain([Math.min(-0.1, ...changes), Math.max(0.1, ...changes)])
      .nice()
      .range([GAP_BOTTOM, GAP_TOP]),
  );
  const line = (points: readonly Point[], scale: (v: number) => number): string =>
    points.map((p) => `${x(p.t).toFixed(1)},${scale(p.value).toFixed(1)}`).join(" ");

  let active = $state(-1);
  let tipY = $state(0);
  const shown = $derived(days[active]);
  const readout = $derived(
    [latest, ...between.toReversed(), oldest].flatMap((rung) => {
      const value = rung.points.find((p) => p.t === shown)?.value;
      const change = rung.changes.find((c) => c.t === shown)?.value;
      return value === undefined ? [] : [{ rung, value, change }];
    }),
  );
  /** A value at a precision that separates close vintages: "5.91", "465.9", "218,000". */
  const formatValue = (v: number): string =>
    v >= 1000 ? formatCount(Math.round(v)) : v.toFixed(v >= 100 ? 1 : 2);
</script>

<div class="font-chart space-y-2">
  <ul class="flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-secondary">
    <li class="flex items-center gap-1.5">
      <span class="inline-block h-0.5 w-4" style:background-color={color(oldest)}></span>
      published at the end of {year(oldest.t)}
    </li>
    <li class="flex items-center gap-1.5">
      <span
        class="inline-block h-1 w-10"
        style:background="linear-gradient(to right, {between.map(color).join(', ')})"
      ></span>
      each year-end since, the later the darker
    </li>
    <li class="flex items-center gap-1.5">
      <span class="inline-block h-[3px] w-4" style:background-color={color(latest)}></span>
      latest, published {formatDay(latest.t)}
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
        aria-label="{history.label} as published at the end of each year since {year(
          oldest.t,
        )}, and each year's difference from the latest values"
        tabindex="-1"
        {...pointing(
          (px, py) => {
            const off = days.map((t) => Math.abs(t - x.invert(px - pad.left).getTime()));
            active = off.indexOf(Math.min(...off));
            tipY = py;
          },
          () => (active = -1),
        )}
      >
        <g transform="translate({pad.left},{pad.top})">
          <text x={-pad.left} y="-16" class="axis-title">{history.axis}</text>
          {#each y.ticks(4) as v (v)}
            <line x2={inner} y1={y(v)} y2={y(v)} stroke={v === 0 ? ink.axis : ink.hairline} />
            <text x="-6" y={y(v)} dy="0.32em" text-anchor="end" class="tick"
              >{v >= 100_000 ? formatCompact(v) : formatCount(v)}</text
            >
          {/each}
          <text x={-pad.left} y={GAP_TOP - 16} class="axis-title"
            >Difference from the latest value</text
          >
          {#each gap.ticks(4) as v (v)}
            <line x2={inner} y1={gap(v)} y2={gap(v)} stroke={ink.hairline} />
            <text x="-6" y={gap(v)} dy="0.32em" text-anchor="end" class="tick"
              >{v === 0 ? "0" : `${formatSigned(v * 100)}%`}</text
            >
          {/each}
          {#each x.ticks(Math.max(3, Math.floor(inner / 140))) as t (t.getTime())}
            <text x={x(t)} y={GAP_BOTTOM + 18} text-anchor="middle" class="tick"
              >{t.getUTCFullYear()}</text
            >
          {/each}

          {#each drawn as rung (rung.t)}
            <g
              fill="none"
              stroke={color(rung)}
              stroke-width={rung === latest ? 2.5 : rung === oldest ? 2 : 1.25}
              stroke-linejoin="round"
            >
              <polyline points={line(rung.points, y)} />
              <polyline points={line(rung.changes, gap)} />
            </g>
          {/each}

          {#if shown !== undefined}
            <g transform="translate({x(shown)},0)">
              <line y2={GAP_BOTTOM} stroke={ink.primary} />
              {#each readout as { rung, value, change } (rung.t)}
                <circle cy={y(value)} r="3" fill={color(rung)} />
                {#if change !== undefined}
                  <circle cy={gap(change)} r="3" fill={color(rung)} />
                {/if}
              {/each}
            </g>
          {/if}
        </g>
      </svg>

      <input
        class="sr-only"
        type="range"
        min="0"
        max={days.length - 1}
        value={Math.max(0, active)}
        aria-label="Observation date"
        aria-valuetext={shown === undefined
          ? "no date"
          : `${formatDay(shown)}: ${readout.map((r) => `${name(r.rung)} ${formatValue(r.value)}`).join(", ")}`}
        oninput={(ev) => (active = ev.currentTarget.valueAsNumber)}
        onfocus={() => (active = active < 0 ? days.length - 1 : active)}
        onblur={() => (active = -1)}
      />

      {#if shown !== undefined}
        <Tip x={pad.left + x(shown)} y={tipY} {width} {height}>
          <p class="font-semibold">{formatDay(shown)}</p>
          <p class="text-secondary">as published</p>
          <dl
            class="mt-1 grid grid-cols-[auto_1fr_auto] items-center gap-x-2 gap-y-0.5 tabular-nums"
          >
            {#if readout[0]?.rung !== latest}
              <dt class="text-secondary">latest</dt>
              <dd class="col-span-2">withdrawn</dd>
            {/if}
            {#each readout as { rung, value, change } (rung.t)}
              <dt class="flex items-center gap-1.5 text-secondary">
                <span
                  class={["inline-block w-3", rung === latest ? "h-[3px]" : "h-0.5"]}
                  style:background-color={color(rung)}
                ></span>
                {name(rung)}
              </dt>
              <dd class={["text-right", (rung === latest || rung === oldest) && "font-semibold"]}>
                {formatValue(value)}
              </dd>
              <dd class="text-right text-secondary">
                {change === undefined || rung === latest ? "" : formatChange(change)}
              </dd>
            {/each}
          </dl>
        </Tip>
      {/if}
    {/if}
  </div>
</div>
