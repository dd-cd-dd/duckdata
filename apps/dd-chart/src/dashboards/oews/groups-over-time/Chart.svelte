<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { familyOf } from "../data";
  import { formatChange, formatJobs, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import { MOVED_IN, NEW_ESTIMATOR, PANDEMIC, type Group, type Groups } from "./model";

  // One panel per major group, fastest growth first, all on one scale: jobs over the group's jobs
  // in the first May. The pointer picks a year for every panel and a group for the tooltip.
  let { data }: { data: Groups } = $props();

  const GUTTER = 36;
  const GAP = { x: 14, y: 18 } as const;
  const HEAD = 18;
  const PLOT_H = 96;
  const FOOT = 16;
  const ROW_H = HEAD + PLOT_H + FOOT + GAP.y;
  /** The narrowest panel, which holds the longest header. */
  const MIN_W = 176;

  let width = $state(0);
  const cols = $derived(
    Math.max(2, Math.min(6, Math.floor((width - GUTTER + GAP.x) / (MIN_W + GAP.x)))),
  );
  const panelW = $derived(Math.max(0, (width - GUTTER - GAP.x * (cols - 1)) / cols));

  const years = $derived(data.total.points.map((p) => p.year));
  const firstYear = $derived(Math.min(...years));
  const lastYear = $derived(Math.max(...years));
  const xs = $derived(scaleLinear([firstYear, lastYear], [0, panelW]).clamp(true));
  const ratios = $derived(
    [...data.groups, data.total].flatMap((g) =>
      g.points.flatMap((p) => [p.jobs / g.first, p.published / g.first]),
    ),
  );
  const ys = $derived(
    scaleLinear([Math.min(...ratios) - 0.04, Math.max(...ratios) + 0.04], [PLOT_H, 0]),
  );

  /** The group's name, or its first part where the whole would run into the change beside it. */
  const heading = (g: Group, change: string): string =>
    textWidth(g.short, TEXT.markLabel, 600) + textWidth(change, TEXT.markLabel, 600) + 6 <= panelW
      ? g.short
      : (g.short.split(/,| and /)[0] ?? g.short);

  const line = (g: Group, value: "jobs" | "published") =>
    g.points.map((p) => `${String(xs(p.year))},${String(ys(p[value] / g.first))}`).join(" ");
  const at = (g: Group, y: number) => g.points.find((p) => p.year === y);

  let picked = $state<number>();
  const year = $derived(picked ?? lastYear);
  let pointer = $state.raw<{ readonly x: number; readonly y: number; readonly group: Group }>();

  function point(e: PointerEvent & { currentTarget: SVGSVGElement }) {
    const box = e.currentTarget.getBoundingClientRect();
    const [x, y] = [e.clientX - box.left, e.clientY - box.top];
    const pitch = panelW + GAP.x;
    const col = Math.max(0, Math.min(cols - 1, Math.floor((x - GUTTER + GAP.x / 2) / pitch)));
    const group = data.groups[Math.floor(y / ROW_H) * cols + col];
    pointer = group && { x, y, group };
    picked = Math.round(xs.invert(x - GUTTER - col * pitch));
  }
  function clear() {
    pointer = undefined;
    picked = undefined;
  }
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") clear();
    const delta = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
    if (delta === 0) return;
    e.preventDefault();
    picked = Math.max(firstYear, Math.min(lastYear, year + delta));
  }
</script>

<p class="font-chart axis-title">Change in jobs from May {firstYear}; figures for May {year}</p>
<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- The arrow keys move the year every panel reads, so the chart is a slider over the years. -->
    <svg
      {width}
      height={Math.ceil(data.groups.length / cols) * ROW_H - GAP.y}
      role="slider"
      tabindex="0"
      aria-valuemin={firstYear}
      aria-valuemax={lastYear}
      aria-valuenow={year}
      aria-valuetext="May {year}: all jobs {formatChange(
        (at(data.total, year)?.jobs ?? 0) / data.total.first,
      )} on {firstYear}"
      aria-label="Jobs in each major occupation group, {firstYear} to {lastYear}, as a change from {firstYear}; left and right arrows pick the year"
      class="touch-pan-y overflow-visible outline-none select-none focus-visible:ring-2 focus-visible:ring-axis"
      onpointerdown={point}
      onpointermove={point}
      onpointercancel={clear}
      onpointerleave={(e) => {
        // A tapped year stays after the finger lifts.
        if (e.pointerType === "mouse") clear();
      }}
      onblur={clear}
      {onkeydown}
    >
      {#each data.groups as g, i (g.code)}
        {@const ratio = (at(g, year)?.jobs ?? 0) / g.first}
        {@const color = familyOf(g.code).color}
        <g
          transform="translate({GUTTER + (i % cols) * (panelW + GAP.x)},{Math.floor(i / cols) *
            ROW_H})"
        >
          <text y={12} class="mark-label font-semibold" fill={ink.primary}
            >{heading(g, formatChange(ratio))}</text
          >
          <text
            x={panelW}
            y={12}
            text-anchor="end"
            class="mark-label font-semibold tabular-nums"
            fill={ink.primary}>{formatChange(ratio)}</text
          >
          <g transform="translate(0,{HEAD})">
            <rect
              x={xs(PANDEMIC - 0.3)}
              width={xs(PANDEMIC + 0.3) - xs(PANDEMIC - 0.3)}
              height={PLOT_H}
              fill={ink.wash}
            />
            <line x1={xs(NEW_ESTIMATOR)} x2={xs(NEW_ESTIMATOR)} y2={PLOT_H} stroke={ink.axis} />
            {#each ys.ticks(3) as t (t)}
              <line x2={panelW} y1={ys(t)} y2={ys(t)} stroke={t === 1 ? ink.axis : ink.hairline} />
              {#if i % cols === 0}
                <text x={-5} y={ys(t)} dy="0.32em" text-anchor="end" class="tick"
                  >{formatChange(t)}</text
                >
              {/if}
            {/each}
            {#if picked !== undefined}
              <line x1={xs(year)} x2={xs(year)} y2={PLOT_H} stroke={ink.secondary} />
            {/if}
            <polyline points={line(data.total, "jobs")} fill="none" stroke={ink.mixed} />
            <g fill="none" stroke={color} stroke-width="2" stroke-linecap="round">
              {#if g.move}
                <!-- From MOVED_IN on it lies under the solid line. -->
                <polyline points={line(g, "published")} stroke-dasharray="0.1 4.5" />
              {/if}
              <polyline points={line(g, "jobs")} stroke-linejoin="round" />
            </g>
            <circle cx={xs(year)} cy={ys(ratio)} r={pointer?.group === g ? 4.5 : 3} fill={color} />
            <text y={PLOT_H + 15} class="tick">{firstYear}</text>
            <text x={panelW} y={PLOT_H + 15} text-anchor="end" class="tick">{lastYear}</text>
          </g>
        </g>
      {/each}
    </svg>

    {#if pointer}
      {@const g = pointer.group}
      {@const p = at(g, year)}
      {@const all = at(data.total, year)}
      {@const before = at(g, year - 1)}
      {#if p && all}
        <Tip
          width={288}
          top={pointer.y + 16}
          left={pointer.x > width / 2 ? pointer.x - 302 : pointer.x + 14}
        >
          <p class="font-semibold">{g.name}</p>
          <p class="mt-1 tabular-nums">
            May {year}: <span class="font-semibold">{formatJobs(p.jobs)}</span> jobs, {formatChange(
              p.jobs / g.first,
            )} on {firstYear}
          </p>
          <p class="text-secondary tabular-nums">
            {#if before}{formatChange(p.jobs / before.jobs)} on May {before.year};{/if}
            all jobs {formatChange(all.jobs / data.total.first)} on {firstYear}
          </p>
          {#if g.move && p.published !== p.jobs}
            <p class="mt-1 text-secondary">
              Published as {formatJobs(p.published)}: {g.move.what} were counted in {g.move.to ===
              g.code
                ? "another group"
                : "this group"} until {MOVED_IN}.
            </p>
          {/if}
          {#if year === PANDEMIC}
            <p class="mt-1 text-secondary">May {PANDEMIC}: two months into the pandemic.</p>
          {:else if year === NEW_ESTIMATOR}
            <p class="mt-1 text-secondary">
              May {NEW_ESTIMATOR}: a new estimator and the full 2018 classification.
            </p>
          {/if}
        </Tip>
      {/if}
    {/if}
  {/if}
</div>
