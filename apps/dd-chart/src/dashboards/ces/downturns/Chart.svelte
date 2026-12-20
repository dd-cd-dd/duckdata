<script lang="ts">
  // Two views of one set of downturns, sharing a highlighted episode: the whole series with each
  // downturn shaded, and every downturn's track laid from its own peak.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatChange, formatJobs, formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import { formatMonths, span, type Episode, type Month, type TrackPoint } from "./model";

  let {
    series,
    episodes,
    active = $bindable(""),
  }: {
    series: readonly Month[];
    episodes: readonly Episode[];
    /** The highlighted episode's key, or "". */
    active: string;
  } = $props();

  // Both axes say when, so colour is only for the two downturns that stand out, in the strip and the
  // tracks alike: the deepest, and the slowest to recover. The last six are named over their ends.
  const RECENT = 6;
  const recent = (i: number): boolean => i >= episodes.length - RECENT;
  const lowest = $derived(
    episodes.reduce<Episode | undefined>(
      (low, e) => (low === undefined || e.depth < low.depth ? e : low),
      undefined,
    ),
  );
  const slowest = $derived(
    episodes.reduce<Episode | undefined>(
      (most, e) => (most === undefined || span(e) > span(most) ? e : most),
      undefined,
    ),
  );
  const colour = (e: Episode): string | undefined =>
    e === lowest ? palette.categorical[0] : e === slowest ? palette.categorical[1] : undefined;
  const legend = $derived(
    lowest === undefined || slowest === undefined
      ? []
      : [
          ...(lowest === slowest
            ? [{ paint: colour(lowest), text: `${lowest.label}, the deepest and slowest` }]
            : [
                { paint: colour(lowest), text: `${lowest.label}, the deepest` },
                { paint: colour(slowest), text: `${slowest.label}, the slowest to recover` },
              ]),
          { paint: undefined, text: "other downturns" },
        ],
  );

  let width = $state(0);
  const pad = { left: 44, right: 16, bottom: 38 };
  const inner = $derived(Math.max(0, width - pad.left - pad.right));

  // The tracks: months since the peak across, share of the peak down. Above the plot, rows of
  // names for the recent downturns, each over the month it got back to its peak.
  const PLOT_H = 340;
  const ROW = 15;
  /** Room above the plot for the dots at the peak, below the names. */
  const RIM = 5;
  const longest = $derived(Math.max(12, ...episodes.map(span)));
  const tx = $derived(
    scaleLinear()
      .domain([0, Math.ceil((longest + 1) / 12) * 12])
      .range([0, inner]),
  );
  const deepest = $derived(Math.min(-0.02, ...episodes.map((e) => e.depth)));
  const highest = $derived(Math.max(0, ...episodes.map((e) => e.track.at(-1)?.share ?? 0)));
  const floor = $derived(Math.floor(deepest * 50) / 50);
  const ty = $derived(scaleLinear().domain([floor, highest]).range([PLOT_H, 0]));
  const years = $derived(
    Array.from({ length: Math.floor((tx.domain()[1] ?? 0) / 12) + 1 }, (_, k) => k * 12),
  );
  const shares = $derived(
    Array.from({ length: Math.round(-floor / 0.02) + 1 }, (_, k) => -k * 0.02),
  );
  // Greedy rows, nearest first: a name takes the lowest row where it clears the name before it.
  const ends = $derived.by(() => {
    const reach: number[] = [];
    return episodes
      .map((e, i) => ({ e, i }))
      .filter(({ i }) => recent(i))
      .toSorted((a, b) => span(a.e) - span(b.e))
      .map(({ e, i }) => {
        const text = `${e.label} · ${String(span(e))}${e.regained ? "" : "+"} mo`;
        const x = tx(span(e));
        const half = text.length * 3.3;
        const free = reach.findIndex((r) => r < x - half - 8);
        const row = free < 0 ? reach.length : free;
        reach[row] = x + half;
        return { e, i, x: Math.min(Math.max(x, half), inner - half), dot: x, row, text };
      });
  });
  const top = $derived(Math.max(1, ...ends.map((l) => l.row + 1)) * ROW + 8 + RIM);
  const trackH = $derived(top + PLOT_H + pad.bottom);
  const path = (track: readonly TrackPoint[]): string =>
    track
      .map((p, i) => `${i === 0 ? "M" : "L"}${tx(p.t).toFixed(1)},${ty(p.share).toFixed(1)}`)
      .join("");

  // The strip: the whole series, every downturn shaded from its peak to the month it got back.
  const STRIP_H = 104;
  const STRIP_BASE = STRIP_H - 22;
  const first = $derived(series[0]?.month ?? 0);
  const last = $derived(series.at(-1)?.month ?? 0);
  const sx = $derived(scaleLinear().domain([first, last]).range([0, inner]));
  const sy = $derived(
    scaleLinear()
      .domain([0, Math.max(...series.map((m) => m.jobs))])
      .range([STRIP_BASE, 4]),
  );
  const level = $derived(
    series
      .map((m, i) => `${i === 0 ? "M" : "L"}${sx(m.month).toFixed(1)},${sy(m.jobs).toFixed(1)}`)
      .join(""),
  );
  const decades = $derived(
    Array.from(
      { length: Math.floor(last / 120) - Math.ceil(first / 120) + 1 },
      (_, k) => (Math.ceil(first / 120) + k) * 120,
    ),
  );

  // Hover: the track point nearest the pointer, within reach; the strip's bands are their own
  // targets. `pointer` is set only while the pointer is over the tracks.
  let pointer = $state<{ readonly x: number; readonly y: number; readonly t: number }>();
  const REACH = 32;
  function nearest(px: number, py: number): { key: string; t: number } | undefined {
    let best: { key: string; t: number; d: number } | undefined;
    for (const e of episodes)
      for (const p of e.track) {
        const d = Math.hypot(tx(p.t) - px, ty(p.share) - py);
        if (d < REACH && (best === undefined || d < best.d)) best = { key: e.key, t: p.t, d };
      }
    return best;
  }
  const shown = $derived(episodes.find((e) => e.key === active));
  const at = $derived(shown && pointer ? shown.track.find((p) => p.t === pointer?.t) : undefined);
  // The earliest first, then the recent ones, then the coloured, and the highlighted one on top.
  const order = $derived(
    episodes
      .map((e, i) => ({ e, i }))
      .toSorted(
        (a, b) =>
          Number(a.e.key === active) - Number(b.e.key === active) ||
          Number(colour(a.e) !== undefined) - Number(colour(b.e) !== undefined) ||
          Number(recent(a.i)) - Number(recent(b.i)),
      ),
  );
  const LABEL = {
    "font-size": 12,
    "paint-order": "stroke",
    stroke: ink.surface,
    "stroke-width": 3,
    "stroke-linejoin": "round",
  } as const;
</script>

<div bind:clientWidth={width} class="font-chart space-y-2">
  {#if width > 0}
    <svg
      {width}
      height={STRIP_H}
      role="img"
      aria-label="Total nonfarm payroll jobs since 1939, downturns shaded"
    >
      <g transform="translate({pad.left},0)">
        {#each sy.ticks(3) as v (v)}
          <text x="-6" y={sy(v)} dy="0.32em" text-anchor="end" font-size="11" fill={ink.secondary}
            >{v === 0 ? "0" : `${String(v / 1e6)}M`}</text
          >
        {/each}
        <g>
          {#each sy.ticks(3) as v (v)}
            <line
              x1="0"
              x2={inner}
              y1={sy(v)}
              y2={sy(v)}
              stroke={v === 0 ? ink.axis : ink.hairline}
            />
          {/each}
          {#each episodes as e (e.key)}
            <rect
              x={sx(e.peak.month)}
              y="0"
              width={Math.max(2, sx(e.end.month) - sx(e.peak.month))}
              height={STRIP_BASE}
              fill={colour(e) ?? ink.axis}
              fill-opacity={(active === e.key ? 0.9 : active === "" ? 0.7 : 0.25) *
                (colour(e) === undefined ? 0.6 : 1)}
              role="presentation"
              onpointerenter={() => {
                active = e.key;
                pointer = undefined;
              }}
              onpointerleave={() => (active = "")}
            />
          {/each}
          <path
            d={level}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
            pointer-events="none"
          />
        </g>
        {#each decades as m (m)}
          <text
            x={sx(m)}
            y={STRIP_BASE + 15}
            text-anchor="middle"
            font-size="11"
            fill={ink.secondary}>{String(m / 12)}</text
          >
        {/each}
      </g>
    </svg>

    <ul class="flex flex-wrap gap-x-4 gap-y-1 pl-11 text-xs text-secondary">
      {#each legend as entry (entry.text)}
        <li class="inline-flex items-center gap-1.5">
          <span
            class={[
              "w-6",
              entry.paint === undefined ? "h-0.5 bg-mixed" : "h-1 border-y border-ink",
            ]}
            style:background-color={entry.paint}
          ></span>
          {entry.text}
        </li>
      {/each}
    </ul>

    <div
      class="relative outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink"
    >
      <svg
        {width}
        height={trackH}
        role="img"
        aria-label="Each downturn's jobs as a share of its peak, by months since the peak"
        onpointermove={(ev) => {
          const r = ev.currentTarget.getBoundingClientRect();
          const [x, y] = [ev.clientX - r.left, ev.clientY - r.top];
          const hit = nearest(x - pad.left, y - top);
          active = hit?.key ?? "";
          pointer = hit && { x, y, t: hit.t };
        }}
        onpointerleave={() => {
          active = "";
          pointer = undefined;
        }}
      >
        <g transform="translate({pad.left},{top})">
          {#each shares as v (v)}
            <text x="-6" y={ty(v)} dy="0.32em" text-anchor="end" font-size="11" fill={ink.secondary}
              >{v === 0 ? "peak" : formatChange(v, 0)}</text
            >
          {/each}
          {#each years as m (m)}
            <text x={tx(m)} y={PLOT_H + 16} text-anchor="middle" font-size="11" fill={ink.secondary}
              >{String(m / 12)}</text
            >
          {/each}
          <text x={inner} y={PLOT_H + 32} text-anchor="end" font-size="11" fill={ink.secondary}
            >years after the peak</text
          >
          {#each ends as l (l.e.key)}
            <line
              x1={l.dot}
              x2={l.dot}
              y1={-RIM}
              y2={-l.row * ROW - RIM - 4}
              stroke={ink.axis}
              opacity={active === "" || active === l.e.key ? 1 : 0.3}
            />
            <text
              x={l.x}
              y={-l.row * ROW - RIM - 7}
              text-anchor="middle"
              {...LABEL}
              font-weight={active === l.e.key ? 600 : 500}
              fill={ink.primary}
              opacity={active === "" || active === l.e.key ? 1 : 0.3}>{l.text}</text
            >
          {/each}
          <g>
            {#each shares as v (v)}
              <line
                x1="0"
                x2={inner}
                y1={ty(v)}
                y2={ty(v)}
                stroke={v === 0 ? ink.axis : ink.hairline}
              />
            {/each}
            {#each ends as l (l.e.key)}
              <line
                x1={l.dot}
                x2={l.dot}
                y1={ty(l.e.track.at(-1)?.share ?? 0)}
                y2={-RIM}
                stroke={ink.axis}
                opacity={active === "" || active === l.e.key ? 1 : 0.3}
              />
            {/each}
            {#each order as { e, i } (e.key)}
              {@const on = active === e.key}
              {@const end = e.track.at(-1)}
              {@const fill = colour(e)}
              {@const weight = on ? 3 : fill !== undefined ? 2.5 : recent(i) ? 1.75 : 1.25}
              {@const dash = e.regained ? undefined : "4 3"}
              <g
                opacity={active === "" || on ? 1 : 0.2}
                class="motion-safe:transition-opacity motion-safe:duration-150"
              >
                {#if fill !== undefined}
                  <path
                    d={path(e.track)}
                    fill="none"
                    stroke={ink.primary}
                    stroke-width={weight + 1.5}
                    stroke-linejoin="round"
                    stroke-dasharray={dash}
                  />
                {/if}
                <path
                  d={path(e.track)}
                  fill="none"
                  stroke={fill ?? (recent(i) || on ? ink.secondary : ink.mixed)}
                  stroke-width={weight}
                  stroke-linejoin="round"
                  stroke-dasharray={dash}
                />
                {#if e.regained && end}
                  <circle
                    cx={tx(end.t)}
                    cy={ty(end.share)}
                    r={recent(i) || on ? 4 : 2.5}
                    fill={fill ?? (recent(i) || on ? ink.secondary : ink.mixed)}
                    stroke={fill === undefined ? ink.surface : ink.primary}
                    stroke-width={fill === undefined ? 1.5 : 1}
                  />
                {/if}
              </g>
            {/each}
            {#if at}
              <circle
                cx={tx(at.t)}
                cy={ty(at.share)}
                r="4"
                fill={ink.surface}
                stroke={ink.primary}
                stroke-width="2"
                pointer-events="none"
              />
            {/if}
          </g>
        </g>
      </svg>
      <input
        class="sr-only"
        type="range"
        min="0"
        max={Math.max(0, episodes.length - 1)}
        step="1"
        value={Math.max(
          0,
          episodes.findIndex((e) => e.key === active),
        )}
        aria-label="Downturns in date order: arrow keys step through them"
        aria-valuetext={shown
          ? `${shown.label}: ${formatChange(shown.depth)} at the trough, ${shown.regained ? `back to its peak after ${formatMonths(span(shown))}` : "not yet back to its peak"}`
          : "no downturn"}
        oninput={(ev) => {
          active = episodes[ev.currentTarget.valueAsNumber]?.key ?? "";
          pointer = undefined;
        }}
        onfocus={() => (active = active === "" ? (episodes.at(-1)?.key ?? "") : active)}
        onblur={() => (active = "")}
      />
      {#if shown}
        <!-- At the pointer on the tracks; at the trough for the strip, the table and the keyboard. -->
        {@const swatch = colour(shown)}
        {@const x = pointer?.x ?? pad.left + tx(shown.trough.month - shown.peak.month)}
        {@const y = pointer?.y ?? top + ty(shown.depth)}
        <Tip
          title={shown.label}
          {...swatch === undefined ? {} : { swatch }}
          facts={[
            {
              label: "Peak",
              value: `${formatMonth(shown.peak.month)} · ${formatJobs(shown.peak.jobs)}`,
            },
            {
              label: "Trough",
              value: `${formatMonth(shown.trough.month)} · ${formatJobs(shown.trough.jobs)}`,
            },
            {
              label: "Fall",
              value: `${formatChange(shown.depth)} · ${formatJobs(shown.peak.jobs - shown.trough.jobs)}`,
              strong: true,
            },
            {
              label: "Regained",
              value: shown.regained
                ? `${formatMonth(shown.end.month)} · ${formatMonths(span(shown))}`
                : `not yet · ${formatMonths(span(shown))} on`,
              strong: true,
            },
            ...(at
              ? [
                  {
                    label: formatMonth(shown.peak.month + at.t),
                    value: `${formatChange(at.share)} · ${formatJobs(at.jobs)}`,
                  },
                ]
              : []),
          ]}
          at={{
            left: x + 268 > width ? Math.max(0, x - 268) : x + 12,
            top: y + 150 > trackH ? Math.max(0, y - 150) : y + 12,
          }}
        />
      {/if}
    </div>
  {/if}
</div>
