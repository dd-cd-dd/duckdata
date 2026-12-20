<script lang="ts">
  import { scaleLinear, scaleLog } from "d3-scale";
  import { ink } from "../../../palette";
  import { formatCompact, formatMultiple, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { growth, type StateJobs, type StateSeries } from "./model";

  // One line per statewide unit on a log scale. Hover (or a table-view row) brings one state
  // forward; a region picked in the key brings its states forward.
  let {
    data,
    pointed = $bindable(""),
    region,
  }: { data: StateJobs; pointed?: string; region: string } = $props();

  const M = { top: 10, right: 118, bottom: 26, left: 46 } as const;
  const LABEL_GAP = 13;
  let width = $state(0);
  const height = $derived(width < 640 ? 420 : 520);
  const plotW = $derived(Math.max(0, width - M.left - M.right));
  const plotH = $derived(height - M.top - M.bottom);

  const lows = $derived(data.states.flatMap((s) => s.points.map((p) => p.jobs)));
  const xs = $derived(scaleLinear().domain([data.firstYear, data.lastYear]).range([0, plotW]));
  const ys = $derived(
    scaleLog()
      .domain([Math.min(...lows) * 0.9, Math.max(...lows) * 1.1])
      .range([plotH, 0]),
  );
  const yTicks = $derived(
    [1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7, 3e7].filter((t) => {
      const [lo, hi] = ys.domain();
      return lo !== undefined && hi !== undefined && t >= lo && t <= hi;
    }),
  );
  const xTicks = $derived(
    Array.from({ length: 10 }, (_, i) => 1940 + i * 10).filter(
      (y) => y >= data.firstYear && y <= data.lastYear && (width >= 640 || y % 20 === 0),
    ),
  );
  /** The picked region over the rest, and the labelled lines over their neighbours. */
  const drawn = $derived.by(() => {
    const rank = (s: StateSeries) =>
      (s.region === region ? 2 : 0) + (data.labelled.has(s.fips) ? 1 : 0);
    return data.states.toSorted((a, b) => rank(a) - rank(b));
  });
  const path = (s: StateSeries) =>
    s.points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xs(p.year).toFixed(1)},${ys(p.jobs).toFixed(1)}`)
      .join("");

  // Right-edge names (the labelled lines and the hovered one), pushed apart to LABEL_GAP and back
  // up if they run off the bottom.
  const labels = $derived.by(() => {
    const placed = data.states
      .filter((s) => data.labelled.has(s.fips) || s.fips === pointed)
      .map((s) => ({ s, y: ys(s.last.jobs) }))
      .toSorted((a, b) => a.y - b.y);
    for (let i = 1; i < placed.length; i++) {
      const [prev, here] = [placed[i - 1], placed[i]];
      if (prev && here) here.y = Math.max(here.y, prev.y + LABEL_GAP);
    }
    for (let i = placed.length - 1; i >= 0; i--) {
      const [here, next] = [placed[i], placed[i + 1]];
      if (here) here.y = Math.min(here.y, next ? next.y - LABEL_GAP : plotH);
    }
    return placed;
  });

  let pointer = $state<{ readonly x: number; readonly y: number }>();
  const hovered = $derived(data.states.find((s) => s.fips === pointed));
  const at = $derived.by(() => {
    if (!hovered) return undefined;
    const year = pointer ? Math.round(xs.invert(pointer.x)) : hovered.last.year;
    return (
      hovered.points.find((p) => p.year === year) ??
      (year < hovered.first.year ? hovered.first : hovered.last)
    );
  });

  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (!box) return;
    const [x, y] = [e.clientX - box.left - M.left, e.clientY - box.top - M.top];
    pointer = { x, y };
    const year = Math.round(xs.invert(Math.max(0, Math.min(plotW, x))));
    let best: { fips: string; d: number } = { fips: "", d: 28 };
    for (const s of data.states) {
      const p = s.points.find((q) => q.year === year);
      const d = p ? Math.abs(ys(p.jobs) - y) : Infinity;
      if (d < best.d) best = { fips: s.fips, d };
    }
    pointed = best.fips;
  }
  function leave() {
    pointer = undefined;
    pointed = "";
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="img"
      aria-label="Annual nonfarm jobs by state, {data.firstYear} to {data.lastYear}, log scale"
      class="touch-none select-none"
      onpointermove={move}
      onpointerleave={leave}
    >
      <g transform="translate({M.left},{M.top})">
        {#each yTicks as t (t)}
          <line x1={0} x2={plotW} y1={ys(t)} y2={ys(t)} stroke={ink.hairline} />
          <text
            x={-6}
            y={ys(t)}
            dy="0.32em"
            text-anchor="end"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{formatCompact(t)}</text
          >
        {/each}
        {#each xTicks as y (y)}
          <text
            x={xs(y)}
            y={plotH + 18}
            text-anchor="middle"
            class="text-[11px] tabular-nums"
            fill={ink.secondary}>{y}</text
          >
        {/each}
        <line x1={0} x2={plotW} y1={plotH} y2={plotH} stroke={ink.axis} />

        {#each drawn as s (s.fips)}
          {@const named = data.labelled.has(s.fips)}
          {@const out = region !== "" && s.region !== region}
          {@const w = named || region !== "" ? 2 : 1.25}
          <!-- Edged in black, as the yellow and the blue are pale on the page. -->
          <g fill="none" stroke-linejoin="round" opacity={hovered ? 0.25 : out ? 0.5 : 1}>
            {#if !out}
              <path d={path(s)} stroke={ink.primary} stroke-width={w + (named ? 1.5 : 1)} />
            {/if}
            <path d={path(s)} stroke={out ? ink.axis : s.colour} stroke-width={w} />
          </g>
        {/each}

        {#each data.passings as p (p.state.fips)}
          <circle cx={xs(p.year)} cy={ys(p.jobs)} r={4} fill={ink.primary} />
          <text
            x={xs(p.year)}
            y={ys(p.jobs) - 9}
            text-anchor="middle"
            class="text-[11px] tabular-nums"
            fill={ink.primary}>{p.year}</text
          >
        {/each}

        {#if hovered}
          {#each [{ stroke: ink.primary, w: 4.5 }, { stroke: hovered.colour, w: 3 }] as l (l.w)}
            <path
              d={path(hovered)}
              fill="none"
              stroke={l.stroke}
              stroke-width={l.w}
              stroke-linejoin="round"
            />
          {/each}
          {#if at}
            <circle
              cx={xs(at.year)}
              cy={ys(at.jobs)}
              r={4.5}
              fill={hovered.colour}
              stroke={ink.primary}
            />
          {/if}
        {/if}

        {#each labels as { s, y } (s.fips)}
          <text
            x={plotW + 6}
            {y}
            dy="0.32em"
            class="text-[11px]"
            fill={ink.primary}
            font-weight={s.fips === pointed ? 600 : 400}>{s.name}</text
          >
        {/each}
      </g>
    </svg>

    {#if hovered && at}
      <Tip
        {...beside(M.left + xs(at.year), width, 14)}
        top={M.top + ys(at.jobs) + (ys(at.jobs) < 90 ? 14 : -78)}
        title={hovered.name}
        sub={hovered.region === "Territory" ? "territory" : hovered.region}
        facts={[
          { label: String(at.year), value: `${formatCompact(at.jobs)} jobs`, strong: true },
          { label: "Rank", value: `${ordinal(at.rank)} of ${String(at.units)}` },
          {
            label: `Against ${String(hovered.first.year)}`,
            value: formatMultiple(at.jobs / hovered.first.jobs),
          },
          ...(at.year === hovered.last.year
            ? []
            : [
                {
                  label: `By ${String(hovered.last.year)}`,
                  value: formatMultiple(growth(hovered)),
                },
              ]),
        ]}
      />
    {/if}
  {/if}
</div>
