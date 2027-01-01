<script lang="ts">
  // Two views of one set of downturns, sharing a highlighted episode: the whole series with each
  // downturn shaded, and every downturn's track laid from its own peak.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatChange, formatJobs, formatMonth } from "../format";
  import Tip from "../Tip.svelte";
  import type { Episode, Month } from "./model";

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
  // tracks alike: the deepest and the longest. Those since 1980 are darker, and named over their ends.
  const deepest = $derived(Math.min(...episodes.map((e) => e.depth)));
  const longest = $derived(Math.max(...episodes.map((e) => e.months)));
  const colour = (e: Episode): string | undefined =>
    e.depth === deepest
      ? palette.categorical[0]
      : e.months === longest
        ? palette.categorical[1]
        : undefined;
  const recent = (e: Episode): boolean => e.peak.month >= 1980 * 12;

  let width = $state(0);
  const pad = { left: 44, right: 16, bottom: 44 };
  const inner = $derived(width - pad.left - pad.right);
  /** Room for an axis title over a plot. */
  const TITLE = 24;
  const line = (points: readonly { readonly x: number; readonly y: number }[]): string =>
    `M${points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join("L")}`;

  // The tracks: years since the peak across, share of the peak down. Above the plot, rows of
  // names for the recent downturns, each over the month it got back to its peak.
  const PLOT_H = 340;
  const ROW = 16;
  /** Room above the plot for the dots at the peak, below the names. */
  const RIM = 5;
  const tx = $derived(
    scaleLinear()
      .domain([0, Math.ceil(longest / 12)])
      .range([0, inner]),
  );
  const ty = $derived(
    scaleLinear()
      .domain([
        Math.floor(deepest * 20) / 20,
        Math.max(...episodes.map((e) => e.end.jobs / e.peak.jobs - 1)),
      ])
      .range([PLOT_H, 0]),
  );
  const place = ({ peak }: Episode, m: Month): { x: number; y: number } => ({
    x: tx((m.month - peak.month) / 12),
    y: ty(m.jobs / peak.jobs - 1),
  });
  // Greedy rows, nearest first: a name takes the lowest row where it clears the name before it.
  const ends = $derived.by(() => {
    const reach: number[] = [];
    return episodes
      .filter(recent)
      .toSorted((a, b) => a.months - b.months)
      .map((e) => {
        const dot = place(e, e.end);
        const half = e.label.length * 3.4;
        const free = reach.findIndex((r) => r < dot.x - half - 8);
        const row = free < 0 ? reach.length : free;
        reach[row] = dot.x + half;
        const x = Math.min(Math.max(dot.x, half), inner - half);
        return { e, x, dot, y: -row * ROW - RIM - 7 };
      });
  });
  const top = $derived(TITLE + ROW - 7 - Math.min(...ends.map((l) => l.y)));
  const trackH = $derived(top + PLOT_H + pad.bottom);

  // The strip: the whole series, every downturn shaded from its peak to the month it got back.
  const STRIP_H = 128;
  const STRIP_BASE = STRIP_H - 22;
  const sx = $derived(
    scaleLinear()
      .domain([(series[0]?.month ?? 0) / 12, (series.at(-1)?.month ?? 0) / 12])
      .range([0, inner]),
  );
  const sy = $derived(
    scaleLinear()
      .domain([0, Math.max(...series.map((m) => m.jobs))])
      .range([STRIP_BASE, TITLE + 4]),
  );

  // The track point nearest the pointer, within reach. The strip, the table and the keyboard set
  // only `active`.
  const REACH = 32;
  let pointer = $state.raw<{ e: Episode; month: Month; x: number; y: number }>();
  function point(ev: PointerEvent & { currentTarget: SVGElement }) {
    const box = ev.currentTarget.getBoundingClientRect();
    const [x, y] = [ev.clientX - box.left, ev.clientY - box.top];
    pointer = episodes
      .flatMap((e) =>
        e.track.map((month) => {
          const p = place(e, month);
          return { e, month, x, y, away: Math.hypot(p.x + pad.left - x, p.y + top - y) };
        }),
      )
      .filter((p) => p.away < REACH)
      .toSorted((a, b) => a.away - b.away)[0];
    active = pointer?.e.key ?? "";
  }
  // A tap leaves as it ends; what it picked stays until the next tap.
  function leave(ev: PointerEvent) {
    if (ev.pointerType === "touch") return;
    active = "";
    pointer = undefined;
  }
  const shown = $derived(episodes.find((e) => e.key === active));
  const latest = $derived(episodes.at(-1)?.key ?? "");
  const at = $derived(pointer?.e === shown ? pointer : undefined);
  // The earliest first, then the recent ones, then the coloured, and the highlighted one on top.
  const rank = (e: Episode): number =>
    e.key === active ? 3 : colour(e) !== undefined ? 2 : recent(e) ? 1 : 0;
</script>

<div bind:clientWidth={width} class="font-chart space-y-2">
  {#if width > 0}
    <svg
      {width}
      height={STRIP_H}
      role="img"
      aria-label="Total nonfarm payroll jobs since 1939, downturns shaded"
    >
      <text x="0" y="12" class="axis-title">Payroll jobs</text>
      <g transform="translate({pad.left},0)">
        {#each sy.ticks(3) as v (v)}
          <text x="-6" y={sy(v)} dy="0.32em" text-anchor="end" class="tick"
            >{v === 0 ? "0" : `${String(v / 1e6)}M`}</text
          >
          <line x2={inner} y1={sy(v)} y2={sy(v)} stroke={v === 0 ? ink.axis : ink.hairline} />
        {/each}
        {#each episodes as e (e.key)}
          {@const x = sx(e.peak.month / 12)}
          <rect
            {x}
            y={TITLE}
            width={Math.max(2, sx(e.end.month / 12) - x)}
            height={STRIP_BASE - TITLE}
            fill={colour(e) ?? ink.axis}
            fill-opacity={(active === e.key ? 0.9 : active === "" ? 0.7 : 0.25) *
              (colour(e) === undefined ? 0.6 : 1)}
            role="presentation"
            onpointerenter={() => (active = e.key)}
            onpointerleave={leave}
          />
        {/each}
        <path
          d={line(series.map((m) => ({ x: sx(m.month / 12), y: sy(m.jobs) })))}
          fill="none"
          stroke={ink.primary}
          stroke-width="1.5"
          pointer-events="none"
        />
        {#each sx.ticks(width < 560 ? 4 : 9) as year (year)}
          <text x={sx(year)} y={STRIP_BASE + 15} text-anchor="middle" class="tick">{year}</text>
        {/each}
      </g>
    </svg>

    <div
      class="relative outline-offset-2 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-ink"
    >
      <svg
        {width}
        height={trackH}
        role="img"
        aria-label="Each downturn's jobs as a share of its peak, by years since the peak"
        onpointerdown={point}
        onpointermove={point}
        onpointerleave={leave}
      >
        <text x="0" y="12" class="axis-title">Jobs against the peak</text>
        <g transform="translate({pad.left},{top})">
          {#each ty.ticks(4) as v (v)}
            <text x="-6" y={ty(v)} dy="0.32em" text-anchor="end" class="tick"
              >{formatChange(v, 0)}</text
            >
            <line x2={inner} y1={ty(v)} y2={ty(v)} stroke={v === 0 ? ink.axis : ink.hairline} />
          {/each}
          {#each tx.ticks(7) as year (year)}
            <text x={tx(year)} y={PLOT_H + 16} text-anchor="middle" class="tick">{year}</text>
          {/each}
          <text x={inner / 2} y={PLOT_H + 38} text-anchor="middle" class="axis-title"
            >Years since the peak</text
          >
          <!-- Nearest name last: where two share a month, each shows its own colour below its name. -->
          {#each ends.toReversed() as { e, dot, y } (e.key)}
            <line
              x1={dot.x}
              x2={dot.x}
              y1={dot.y}
              y2={y + 3}
              stroke={colour(e) ?? ink.axis}
              opacity={active === "" || active === e.key ? 1 : 0.3}
            />
          {/each}
          <!-- After every leader, so a name's halo breaks the ones that pass behind it. -->
          {#each ends as { e, x, y } (e.key)}
            <text
              {x}
              {y}
              text-anchor="middle"
              class="mark-label"
              paint-order="stroke"
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              font-weight={active === e.key ? 600 : 500}
              fill={ink.primary}
              opacity={active === "" || active === e.key ? 1 : 0.3}>{e.label}</text
            >
          {/each}
          {#each episodes.toSorted((a, b) => rank(a) - rank(b)) as e (e.key)}
            {@const on = active === e.key}
            {@const dark = on || recent(e)}
            {@const stroke = colour(e) ?? (dark ? ink.secondary : ink.mixed)}
            {@const end = place(e, e.end)}
            <g
              opacity={active === "" || on ? 1 : 0.2}
              class="motion-safe:transition-opacity motion-safe:duration-150"
            >
              <path
                d={line(e.track.map((m) => place(e, m)))}
                fill="none"
                {stroke}
                stroke-width={on ? 3 : colour(e) !== undefined ? 2.5 : dark ? 1.75 : 1.25}
                stroke-linejoin="round"
                stroke-dasharray={e.regained ? undefined : "4 3"}
              />
              {#if e.regained}
                <circle
                  cx={end.x}
                  cy={end.y}
                  r={dark ? 4 : 2.5}
                  fill={stroke}
                  stroke={ink.surface}
                  stroke-width="1.5"
                />
              {/if}
            </g>
          {/each}
          {#if at}
            {@const p = place(at.e, at.month)}
            <circle
              cx={p.x}
              cy={p.y}
              r="4"
              fill={ink.surface}
              stroke={ink.primary}
              stroke-width="2"
            />
          {/if}
        </g>
      </svg>
      <input
        class="sr-only"
        type="range"
        min="0"
        max={episodes.length - 1}
        step="1"
        value={episodes.findIndex((e) => e.key === active)}
        aria-label="Downturns in date order: arrow keys step through them"
        aria-valuetext={shown
          ? `${shown.label}: ${formatChange(shown.depth)} at the trough, ${shown.regained ? `back to its peak after ${String(shown.months)} months` : "not yet back to its peak"}`
          : "no downturn"}
        oninput={(ev) => (active = episodes[ev.currentTarget.valueAsNumber]?.key ?? "")}
        onfocus={() => (active ||= latest)}
        onkeydown={(ev) => {
          if (ev.key === "Escape") active = "";
          // With none shown, an arrow brings the latest back; Home and End go where they always do.
          if (active !== "" || !/^(Arrow|Home$|End$)/.test(ev.key)) return;
          ev.preventDefault();
          active = ev.key === "Home" ? (episodes[0]?.key ?? "") : latest;
        }}
        onblur={() => (active = "")}
      />
      {#if shown}
        <Tip
          title={shown.label}
          swatch={colour(shown)}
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
              value: `${shown.regained ? formatMonth(shown.end.month) : "not yet"} · ${String(shown.months)} months${shown.regained ? "" : " on"}`,
              strong: true,
            },
            ...(at
              ? [
                  {
                    label: formatMonth(at.month.month),
                    value: `${formatChange(at.month.jobs / shown.peak.jobs - 1)} · ${formatJobs(at.month.jobs)}`,
                  },
                ]
              : []),
          ]}
          at={at
            ? {
                x: at.x,
                within: width,
                top: at.y + 150 > trackH ? at.y - 150 : at.y + 12,
              }
            : // In the empty corner, clear of the track it describes.
              { x: width, within: width, bottom: pad.bottom + 8 }}
        />
      {/if}
    </div>
  {/if}
</div>
