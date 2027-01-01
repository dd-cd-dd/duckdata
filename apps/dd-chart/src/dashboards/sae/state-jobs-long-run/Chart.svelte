<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatMultiple, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { along, pointing, stepping } from "../ui";
  import type { StateJobs, StateSeries } from "./model";

  // One line per statewide unit on a log scale. Hover, the arrow keys or a table-view row bring one
  // state forward; a region picked in the key brings its states forward.
  let {
    data,
    pointed = $bindable(""),
    region,
  }: { data: StateJobs; pointed?: string; region: string } = $props();

  const M = { top: 34, right: 70, bottom: 26, left: 42 } as const;
  const LABEL_GAP = 14;
  // The range of the data since 1939, which later years can only widen.
  const Y_TICKS = [3e4, 1e5, 3e5, 1e6, 3e6, 1e7];
  let width = $state(0);
  const height = $derived(width < 640 ? 440 : 540);
  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const plotH = $derived(height - M.top - M.bottom);

  const jobs = $derived(data.states.flatMap((s) => s.points.map((p) => p.jobs)));
  const xs = $derived(
    scaleLinear().domain([data.firstYear, data.lastYear]).range([0, plotW]).clamp(true),
  );
  const ys = $derived(
    scaleLog()
      .domain([Math.min(...jobs) * 0.9, Math.max(...jobs) * 1.1])
      .range([plotH, 0]),
  );
  /** The picked region over the rest, and the labelled lines over their neighbours. */
  const drawn = $derived.by(() => {
    const rank = (s: StateSeries) =>
      (s.region === region ? 2 : 0) + (data.labelled.includes(s) ? 1 : 0);
    return data.states.toSorted((a, b) => rank(a) - rank(b));
  });
  const path = (s: StateSeries) =>
    s.points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xs(p.year).toFixed(1)},${ys(p.jobs).toFixed(1)}`)
      .join("");

  // Right-edge names, largest first, each pushed down to clear the one above.
  const labels = $derived.by(() => {
    let above = -Infinity;
    return data.labelled.map((s) => {
      above = Math.max(ys(s.last.jobs), above + LABEL_GAP);
      return { s, y: above };
    });
  });

  /** The year under the pointer or the keyboard's cursor; none while the state is picked in the table. */
  let year = $state<number>();
  const hovered = $derived(data.states.find((s) => s.fips === pointed));
  const at = $derived(hovered?.points.find((p) => p.year === year) ?? hovered?.last);

  function move(px: number, py: number) {
    year = Math.round(xs.invert(px - M.left));
    let best = { fips: "", d: 28 };
    for (const s of data.states) {
      const p = s.points.find((q) => q.year === year);
      const d = p ? Math.abs(ys(p.jobs) + M.top - py) : Infinity;
      if (d < best.d) best = { fips: s.fips, d };
    }
    pointed = best.fips;
  }
  function leave() {
    year = undefined;
    pointed = "";
  }
  /** Left and right along the line; up and down to the state next larger or smaller that year. */
  function step(x: number, y: number) {
    if (!hovered || !at) return data.states[0]?.last;
    if (y === 0) return along(hovered.points, at, x);
    const inYear = data.states.flatMap((s) => s.points.filter((p) => p.year === at.year));
    return along(
      inYear.toSorted((a, b) => a.rank - b.rank),
      at,
      y,
    );
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-label="Annual nonfarm jobs by state, {data.firstYear} to {data.lastYear}, log scale: left and right move between years, up and down between states, Esc leaves"
      aria-valuemin={data.firstYear}
      aria-valuemax={data.lastYear}
      aria-valuenow={at?.year ?? data.lastYear}
      aria-valuetext={hovered &&
        at &&
        `${hovered.name}, ${String(at.year)}: ${formatCompact(at.jobs)} jobs, ${ordinal(at.rank)} of ${String(at.units)}`}
      class="block touch-pan-y outline-none select-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(move, leave)}
      {...stepping(
        () => at,
        step,
        (to) => {
          year = to?.year;
          pointed = data.states.find((s) => s.points.some((p) => p === to))?.fips ?? "";
        },
      )}
    >
      <text x="0" y="12" class="axis-title">Nonfarm jobs</text>
      <g transform="translate({M.left},{M.top})">
        {#each Y_TICKS as t (t)}
          <line x1={0} x2={plotW} y1={ys(t)} y2={ys(t)} stroke={ink.hairline} />
          <text x={-6} y={ys(t)} dy="0.32em" text-anchor="end" class="tick">{formatCompact(t)}</text
          >
        {/each}
        {#each xs.ticks(width < 640 ? 4 : 8) as y (y)}
          <text x={xs(y)} y={plotH + 18} text-anchor="middle" class="tick">{y}</text>
        {/each}
        <line x1={0} x2={plotW} y1={plotH} y2={plotH} stroke={ink.axis} />

        {#each drawn as s (s.fips)}
          {@const out = region !== "" && s.region !== region}
          <path
            d={path(s)}
            fill="none"
            stroke={out ? ink.axis : s.colour}
            stroke-width={region !== "" || data.labelled.includes(s) ? 2 : 1.25}
            stroke-linejoin="round"
            opacity={hovered ? 0.25 : out ? 0.5 : 1}
          />
        {/each}

        {#each data.passings as p (p.state.fips)}
          <circle cx={xs(p.year)} cy={ys(p.jobs)} r={4} fill={ink.primary} />
          <text
            x={Math.min(xs(p.year), plotW - 14)}
            y={ys(p.jobs) - 9}
            text-anchor="middle"
            class="mark-label tabular-nums"
            fill={ink.primary}
            stroke={ink.surface}
            stroke-width="3"
            paint-order="stroke">{p.year}</text
          >
        {/each}

        {#if hovered && at}
          <path
            d={path(hovered)}
            fill="none"
            stroke={hovered.colour}
            stroke-width="3"
            stroke-linejoin="round"
          />
          <circle cx={xs(at.year)} cy={ys(at.jobs)} r={4.5} fill={hovered.colour} />
        {/if}

        {#each labels as { s, y } (s.fips)}
          <text
            x={plotW + 6}
            {y}
            dy="0.32em"
            class="mark-label"
            fill={ink.primary}
            font-weight={s.fips === pointed ? 600 : 400}>{s.name}</text
          >
        {/each}
      </g>
    </svg>

    {#if hovered && at}
      <Tip
        x={M.left + xs(at.year)}
        gap={14}
        top={M.top + ys(at.jobs) - 78}
        title={hovered.name}
        sub={hovered.region}
        facts={[
          { label: String(at.year), value: `${formatCompact(at.jobs)} jobs`, strong: true },
          { label: "Rank", value: `${ordinal(at.rank)} of ${String(at.units)}` },
          // Growth to the hovered year and to the last, once where they are the same.
          ...[...new Set([at, hovered.last])]
            .filter((p) => p !== hovered.first)
            .map((p) => ({
              label: `${String(hovered.first.year)} to ${String(p.year)}`,
              value: formatMultiple(p.jobs / hovered.first.jobs),
            })),
        ]}
      />
    {/if}
  {/if}
</div>
