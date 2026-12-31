<script lang="ts">
  // One supersector: every state's change in share since the first year, the 50 states and DC in
  // black. The pointer picks the nearest line at its year.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { POSTAL } from "../areas";
  import { follow } from "../follow.svelte";
  import { formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { pointing } from "../ui";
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
    /** The point under the pointer, in whichever panel it is: every panel marks its state and year. */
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

  function move(x: number, y: number) {
    const year = Math.round(xs.invert(x));
    const away = (p: Point) => Math.abs(ys(p.change) - y);
    pointed = lines
      .flatMap((l) => l.points.filter((p) => p.year === year))
      .toSorted((a, b) => away(a) - away(b))[0];
  }
</script>

<figure class="m-0 min-w-0">
  <figcaption class="axis-title mb-0.5 pl-[30px] leading-tight">{panel.name}</figcaption>
  <!-- The pointer traces and a click follows; the state menu above is the keyboard's way in. -->
  <div
    bind:clientWidth={width}
    role="presentation"
    class="relative h-[170px] cursor-crosshair touch-pan-y"
    {...pointing(move, () => (pointed = undefined))}
    onclick={() => {
      if (pointed && pointed.fips !== "")
        follow.fips = follow.fips === pointed.fips ? "" : pointed.fips;
    }}
  >
    {#if width > 0}
      <svg
        {width}
        height={HEIGHT}
        role="img"
        aria-label="{panel.name}: change in share of jobs since {shift.firstYear} for {panel.states
          .length} states and territories"
        class="overflow-visible"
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
