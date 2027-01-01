<script lang="ts">
  // One supersector: every state's change in share since the first year, the 50 states and DC in
  // black. The pointer picks the nearest line at its year; the arrow keys move along and between them.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { POSTAL } from "../areas";
  import { follow } from "../follow.svelte";
  import { formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { along, pointing, stepping } from "../ui";
  import { formatPoints, type Line, type Panel, type Point, type Shift } from "./model";

  let {
    panel,
    shift,
    yLabels,
    pointed = $bindable(),
  }: {
    panel: Panel;
    shift: Shift;
    /** Whether this panel carries the y tick labels (the first in its row). */
    yLabels: boolean;
    /** The point under the pointer or the keyboard's cursor, whichever panel it is in: all mark it. */
    pointed: Point | undefined;
  } = $props();

  const HEIGHT = 170;
  const pad = { top: 6, right: 24, bottom: 20, left: 30 };
  let width = $state(0);
  const xs = $derived(
    scaleLinear()
      .domain([shift.firstYear, shift.lastYear])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)])
      .clamp(true),
  );
  const ys = $derived(
    scaleLinear()
      .domain(shift.domain)
      .range([HEIGHT - pad.bottom, pad.top]),
  );
  const path = (l: Line): string =>
    `M${l.points.map((p) => `${xs(p.year).toFixed(1)},${ys(p.change).toFixed(1)}`).join("L")}`;
  const lines = $derived([...panel.states, panel.nation]);
  const here = $derived(lines.find((l) => pointed !== undefined && l.points.includes(pointed)));
  // The lines drawn over the rest: the followed state's, blue, and the one pointed at, orange.
  const marked = $derived(
    lines.flatMap((line) => {
      const { fips } = line.first;
      if (fips !== "" && fips === follow.fips) return [{ line, colour: palette.categorical[0] }];
      if (fips !== pointed?.fips) return [];
      return [{ line, colour: fips === "" ? ink.primary : palette.categorical[1] }];
    }),
  );

  const inYear = (year: number) => lines.flatMap((l) => l.points.filter((p) => p.year === year));
  function move(x: number, y: number) {
    const away = (p: Point) => Math.abs(ys(p.change) - y);
    pointed = inYear(Math.round(xs.invert(x))).toSorted((a, b) => away(a) - away(b))[0];
  }
  /** From the followed state's last year, or the nation's. */
  function step(x: number, y: number) {
    if (!here || !pointed)
      return (lines.find((l) => l.first.fips === follow.fips) ?? panel.nation).last;
    if (y === 0) return along(here.points, pointed, x);
    return along(
      inYear(pointed.year).toSorted((a, b) => b.change - a.change),
      pointed,
      y,
    );
  }
</script>

<figure class="m-0 min-w-0">
  <figcaption class="axis-title mb-0.5 pl-[30px] leading-tight">{panel.name}</figcaption>
  <div bind:clientWidth={width} class="relative h-[170px]">
    {#if width > 0}
      <!-- A click follows the state; from the keyboard, the menu above does. -->
      <svg
        {width}
        height={HEIGHT}
        role="slider"
        tabindex="0"
        aria-label="{panel.name}: change in share of jobs since {shift.firstYear} for {panel.states
          .length} states and territories: left and right move between years, up and down between states, Esc leaves"
        aria-valuemin={shift.firstYear}
        aria-valuemax={shift.lastYear}
        aria-valuenow={pointed?.year ?? shift.lastYear}
        aria-valuetext={here &&
          pointed &&
          `${pointed.name}, ${String(pointed.year)}: ${formatPoints(pointed.change)}`}
        class="block cursor-crosshair touch-pan-y overflow-visible outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
        {...pointing(move, () => (pointed = undefined))}
        {...stepping(
          () => here && pointed,
          step,
          (to) => (pointed = to),
        )}
        onclick={() => {
          if (pointed && pointed.fips !== "")
            follow.fips = follow.fips === pointed.fips ? "" : pointed.fips;
        }}
      >
        {#each ys.ticks(3) as t (t)}
          <line
            x1={pad.left}
            x2={width - pad.right}
            y1={ys(t)}
            y2={ys(t)}
            stroke={t === 0 ? ink.mixed : ink.hairline}
          />
          {#if yLabels}
            <text x={pad.left - 4} y={ys(t)} dy="0.32em" text-anchor="end" class="tick"
              >{t > 0 ? "+" : t < 0 ? "−" : ""}{Math.abs(Math.round(t * 100))}</text
            >
          {/if}
        {/each}
        {#each width < 200 ? [shift.firstYear, shift.lastYear] : xs.ticks(4) as t (t)}
          <text x={xs(t)} y={HEIGHT - 4} text-anchor="middle" class="tick">{t}</text>
        {/each}
        {#if pointed}
          {@const x = xs(pointed.year)}
          <line x1={x} x2={x} y1={pad.top} y2={HEIGHT - pad.bottom} stroke={ink.axis} />
        {/if}
        <g fill="none" stroke-linejoin="round" stroke-linecap="round">
          {#each panel.states as l (l.first.fips)}
            <path d={path(l)} stroke={ink.axis} stroke-width="1" opacity="0.7" />
          {/each}
          <path d={path(panel.nation)} stroke={ink.primary} stroke-width="2" />
          {#each marked as { line, colour } (line)}
            <path d={path(line)} stroke={colour} stroke-width="2.5" />
          {/each}
        </g>
        {#each marked as { line: { first, last, points }, colour } (first)}
          {@const p = points.find((q) => q.year === pointed?.year)}
          {#if p}
            <circle cx={xs(p.year)} cy={ys(p.change)} r="3.5" fill={colour} />
          {/if}
          <!-- One label at a time, so two lines' cannot overlap. -->
          {#if first.fips === (pointed?.fips ?? follow.fips)}
            <text
              x={width - pad.right + 3}
              y={ys(last.change)}
              dy="0.32em"
              class="mark-label"
              font-weight="600"
              fill={ink.primary}>{POSTAL[first.fips] ?? "US"}</text
            >
          {/if}
        {/each}
      </svg>
    {/if}
    {#if here && pointed}
      {@const { name, year, change } = pointed}
      {@const since = `Change since ${String(shift.firstYear)}`}
      <Tip
        x={xs(year)}
        top={ys(change) + 10}
        title={name}
        sub="{panel.name}, share of all jobs"
        facts={[
          ...[...new Set([here.first, pointed])].map((p) => ({
            label: String(p.year),
            value: formatPercent(p.share),
          })),
          { label: since, value: formatPoints(change), strong: true },
          ...panel.nation.points
            .filter((p) => p.year === year && here !== panel.nation)
            .map((p) => ({ label: p.name, value: formatPoints(p.change) })),
        ]}
      >
        {#if here.first.filled}
          <p class="mt-1 text-secondary">
            Early years are the total less the other nine industry groups.
          </p>
        {/if}
      </Tip>
    {/if}
  </div>
</figure>
