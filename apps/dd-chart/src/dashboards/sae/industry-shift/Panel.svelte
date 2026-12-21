<script lang="ts">
  // One supersector: every unit's change in share since the first year, the 50 states and DC in
  // black, the chosen unit in blue. The pointer picks the nearest line at its year.
  import { scaleLinear } from "d3-scale";
  import { ink, palette } from "../../../palette";
  import { formatPercent } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { formatPoints, type Line, type Panel, type Point, type Pointer } from "./model";

  let {
    panel,
    firstYear,
    lastYear,
    domain,
    yLabels,
    chosen,
    pointer,
    onpoint,
    onpick,
  }: {
    panel: Panel;
    firstYear: number;
    lastYear: number;
    domain: readonly [number, number];
    /** Whether this panel carries the y tick labels (the first in its row). */
    yLabels: boolean;
    /** The unit traced in every panel ("" for the 50 states and DC), or undefined. */
    chosen: string | undefined;
    /** The pointer's year, in whichever panel it is, so every panel marks it. */
    pointer: Pointer | undefined;
    onpoint: (at: Pointer | undefined) => void;
    onpick: (fips: string) => void;
  } = $props();

  const HEIGHT = 170;
  const pad = { top: 6, right: 24, bottom: 20, left: 30 };
  const BLUE = palette.categorical[0];
  let width = $state(0);
  const xs = $derived(
    scaleLinear()
      .domain([firstYear, lastYear])
      .range([pad.left, Math.max(pad.left + 1, width - pad.right)]),
  );
  const ys = $derived(
    scaleLinear()
      .domain([domain[0], domain[1]])
      .range([HEIGHT - pad.bottom, pad.top]),
  );
  /** Every 10 points. */
  const yTicks = $derived(
    Array.from(
      { length: Math.floor(domain[1] * 10) - Math.ceil(domain[0] * 10) + 1 },
      (_, i) => (Math.ceil(domain[0] * 10) + i) / 10,
    ),
  );
  /** Every 10 years, or 20 where the panel is too narrow to tell 10 apart. */
  const xTicks = $derived(
    Array.from({ length: lastYear - firstYear + 1 }, (_, i) => firstYear + i).filter(
      (y) => (y - 1990) % (width < 200 ? 20 : 10) === 0,
    ),
  );
  const path = (l: Line): string =>
    l.points
      .map(
        (p, i) =>
          `${i === 0 ? "M" : "L"}${xs(p.year).toFixed(1)},${ys(p.share - l.first).toFixed(1)}`,
      )
      .join("");
  const traced = $derived(
    chosen === undefined
      ? undefined
      : chosen === ""
        ? panel.nation
        : panel.lines.find((l) => l.unit.fips === chosen),
  );
  const at = (l: Line, year: number): Point | undefined => l.points.find((p) => p.year === year);
  const here = $derived(pointer?.code === panel.code ? pointer : undefined);
  const tipLine = $derived(
    here === undefined
      ? undefined
      : here.fips === ""
        ? panel.nation
        : panel.lines.find((l) => l.unit.fips === here.fips),
  );

  function move(e: PointerEvent) {
    const box = e.currentTarget instanceof Element ? e.currentTarget.getBoundingClientRect() : null;
    if (!box) return;
    const year = Math.round(
      xs.invert(Math.min(Math.max(e.clientX - box.left, pad.left), width - pad.right)),
    );
    const change = ys.invert(e.clientY - box.top);
    let best: Line = panel.nation;
    let gap = Infinity;
    for (const l of [panel.nation, ...panel.lines]) {
      const p = at(l, year);
      const d = p === undefined ? Infinity : Math.abs(p.share - l.first - change);
      if (d < gap) [best, gap] = [l, d];
    }
    onpoint({ code: panel.code, year, fips: best.unit.fips });
  }
</script>

<figure class="m-0 min-w-0">
  <figcaption class="axis-title mb-0.5 pl-[30px] leading-tight">{panel.name}</figcaption>
  <!-- The pointer traces and a click pins; the state menu above is the keyboard's way in. -->
  <div
    bind:clientWidth={width}
    role="presentation"
    class="relative h-[170px] cursor-crosshair"
    onpointermove={move}
    onpointerdown={move}
    onpointerleave={() => {
      onpoint(undefined);
    }}
    onclick={() => {
      if (here) onpick(here.fips);
    }}
  >
    {#if width > 0}
      <svg
        {width}
        height={HEIGHT}
        role="img"
        aria-label="{panel.name}: change in share of jobs since {firstYear} for {panel.lines
          .length} states and territories"
        class="overflow-visible"
      >
        {#each yTicks as t (t)}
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
        {#each xTicks as t (t)}
          <text x={xs(t)} y={HEIGHT - 4} text-anchor="middle" class="tick">{t}</text>
        {/each}
        {#if pointer}
          <line
            x1={xs(pointer.year)}
            x2={xs(pointer.year)}
            y1={pad.top}
            y2={HEIGHT - pad.bottom}
            stroke={ink.axis}
          />
        {/if}
        <g fill="none" stroke-linejoin="round" stroke-linecap="round">
          {#each panel.lines as l (l.unit.fips)}
            <path d={path(l)} stroke={ink.axis} stroke-width="1" opacity="0.7" />
          {/each}
          <path d={path(panel.nation)} stroke={ink.primary} stroke-width="2" />
          {#if traced && traced !== panel.nation}
            <path d={path(traced)} stroke={BLUE} stroke-width="2.5" />
          {/if}
        </g>
        {#if traced}
          {@const p = pointer ? at(traced, pointer.year) : undefined}
          <text
            x={width - pad.right + 3}
            y={ys(traced.last - traced.first)}
            dy="0.32em"
            class="mark-label"
            font-weight="600"
            fill={ink.primary}>{traced.unit.postal}</text
          >
          {#if p}
            <circle
              cx={xs(p.year)}
              cy={ys(p.share - traced.first)}
              r="3.5"
              fill={traced === panel.nation ? ink.primary : BLUE}
            />
          {/if}
        {/if}
      </svg>
    {/if}
    {#if here && tipLine}
      {@const p = at(tipLine, here.year)}
      {@const years = [
        firstYear,
        ...(here.year === firstYear || here.year === lastYear ? [] : [here.year]),
        lastYear,
      ]}
      <Tip
        {...beside(xs(here.year), width)}
        top={ys(p ? p.share - tipLine.first : 0) + 10}
        title={tipLine.unit.name}
        sub="{panel.name}, share of all jobs"
        facts={[
          ...years.map((year) => {
            const q = at(tipLine, year);
            return { label: String(year), value: q ? formatPercent(q.share) : "not published" };
          }),
          { label: "Change", value: formatPoints(tipLine.last - tipLine.first), strong: true },
          ...(tipLine === panel.nation
            ? []
            : [
                {
                  label: "50 states and DC",
                  value: formatPoints(panel.nation.last - panel.nation.first),
                },
              ]),
        ]}
      >
        {#if tipLine.filled}
          <p class="mt-1 text-secondary">Early years are the total less the other nine sectors.</p>
        {/if}
      </Tip>
    {/if}
  </div>
</figure>
