<script lang="ts">
  import { scaleLinear } from "d3-scale";
  import { ink } from "../../../palette";
  import { familyOf } from "../data";
  import { formatChange, formatJobs } from "../format";
  import Tip from "../Tip.svelte";
  import { MOVED_IN, NEW_ESTIMATOR, PANDEMIC, at, type Group, type Groups } from "./model";

  // One panel per major group, fastest growth first, all on one index scale (1 = the group's
  // jobs in the first May). The pointer picks a year for every panel and a group for the tooltip.
  let { data, year = $bindable() }: { data: Groups; year: number } = $props();

  const GUTTER = 34;
  const GAP = { x: 14, y: 8 } as const;
  const HEAD = 18;
  const PLOT_H = 96;
  const FOOT = 14;

  let width = $state(0);
  // As many columns as fit panels of at least MIN_W (the longest header), up to six.
  const MIN_W = 176;
  const cols = $derived(
    Math.max(2, Math.min(6, Math.floor((width - GUTTER + GAP.x) / (MIN_W + GAP.x)))),
  );
  const rows = $derived(Math.ceil(data.groups.length / cols));
  const panelW = $derived(Math.max(0, (width - GUTTER - GAP.x * (cols - 1)) / cols));
  const rowH = HEAD + PLOT_H + FOOT + GAP.y;
  const height = $derived(rows * rowH - GAP.y);

  const [firstYear, lastYear] = $derived([data.years[0] ?? 0, data.years.at(-1) ?? 0]);
  const xs = $derived(scaleLinear().domain([firstYear, lastYear]).range([0, panelW]));
  const indexes = $derived(
    [...data.groups, data.total].flatMap((g) =>
      g.points.flatMap((p) => [p.index, p.published / g.first.jobs]),
    ),
  );
  const ys = $derived(
    scaleLinear()
      .domain([Math.min(...indexes) - 0.04, Math.max(...indexes) + 0.04])
      .range([PLOT_H, 0]),
  );
  const yTicks = $derived(
    [0.6, 1, 1.4, 1.8, 2.2].filter((t) => {
      const [lo, hi] = ys.domain();
      return lo !== undefined && hi !== undefined && t >= lo && t <= hi;
    }),
  );
  const step = $derived(panelW / Math.max(1, lastYear - firstYear));

  const origin = (i: number) => ({
    x: GUTTER + (i % cols) * (panelW + GAP.x),
    y: Math.floor(i / cols) * rowH,
  });
  const line = (points: readonly { year: number; y: number }[]) =>
    points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xs(p.year).toFixed(1)},${ys(p.y).toFixed(1)}`)
      .join("");
  const comparable = (g: Group) => line(g.points.map((p) => ({ year: p.year, y: p.index })));
  // The published figures where they differ, joined to the first restated-free year.
  const published = (g: Group) =>
    line(
      g.points
        .filter((p) => p.year <= MOVED_IN)
        .map((p) => ({ year: p.year, y: p.published / g.first.jobs })),
    );
  const reference = $derived(comparable(data.total));

  let pointed = $state.raw<Group>();
  let pointer = $state<{ readonly x: number; readonly y: number }>();

  function move(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : undefined
    )?.getBoundingClientRect();
    if (!box) return;
    const [x, y] = [e.clientX - box.left, e.clientY - box.top];
    const col = Math.floor((x - GUTTER + GAP.x / 2) / (panelW + GAP.x));
    const row = Math.floor(y / rowH);
    const i = row * cols + Math.max(0, Math.min(cols - 1, col));
    pointed = data.groups[i];
    pointer = { x, y };
    const local = x - origin(i).x;
    year = Math.round(xs.invert(Math.max(0, Math.min(panelW, local))));
  }
  function leave() {
    pointed = undefined;
    pointer = undefined;
    year = lastYear;
  }
  function onkeydown(e: KeyboardEvent) {
    const delta = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
    if (delta === 0) return;
    e.preventDefault();
    year = Math.max(firstYear, Math.min(lastYear, year + delta));
  }

  const tip = $derived.by(() => {
    if (!pointed || !pointer) return undefined;
    const p = at(pointed, year);
    const prev = at(pointed, year - 1);
    if (!p) return undefined;
    return { g: pointed, p, prev };
  });
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <!-- The arrow keys move the year every panel reads, so the chart is a slider over the years. -->
    <svg
      {width}
      {height}
      role="slider"
      tabindex="0"
      aria-valuemin={firstYear}
      aria-valuemax={lastYear}
      aria-valuenow={year}
      aria-valuetext="May {year}: all jobs {formatChange(
        at(data.total, year)?.index ?? 1,
      )} on {firstYear}"
      aria-label="Jobs in each of the 22 major occupation groups, {firstYear} to {lastYear}, as a change from {firstYear}; left and right arrows pick the year"
      class="touch-none overflow-visible outline-none select-none focus-visible:ring-2 focus-visible:ring-axis"
      onpointermove={move}
      onpointerleave={leave}
      {onkeydown}
    >
      {#each data.groups as g, i (g.code)}
        {@const o = origin(i)}
        {@const p = at(g, year)}
        {@const below = i + cols >= data.groups.length}
        {@const color = familyOf(g.code).color}
        <g transform="translate({o.x},{o.y})">
          <text x={0} y={12} class="text-[12px] font-medium" fill={ink.primary}>{g.short}</text>
          <text
            x={panelW}
            y={12}
            text-anchor="end"
            class="text-[12px] font-semibold tabular-nums"
            fill={ink.primary}>{p ? formatChange(p.index) : ""}</text
          >
          <g transform="translate(0,{HEAD})">
            <rect
              x={xs(PANDEMIC) - step * 0.3}
              width={step * 0.6}
              y={0}
              height={PLOT_H}
              fill={ink.wash}
            />
            <line
              x1={xs(NEW_ESTIMATOR)}
              x2={xs(NEW_ESTIMATOR)}
              y1={0}
              y2={PLOT_H}
              stroke={ink.axis}
            />
            {#each yTicks as t (t)}
              <line
                x1={0}
                x2={panelW}
                y1={ys(t)}
                y2={ys(t)}
                stroke={t === 1 ? ink.axis : ink.hairline}
              />
            {/each}
            {#if pointer}
              <line x1={xs(year)} x2={xs(year)} y1={0} y2={PLOT_H} stroke={ink.secondary} />
            {/if}
            <path d={reference} fill="none" stroke={ink.mixed} stroke-width={1} />
            <!-- Each line twice, ink under colour: the palest families hardly show without an edge. -->
            {#if g.moved}
              {#each [{ stroke: ink.primary, w: 3.25 }, { stroke: color, w: 2 }] as s (s.w)}
                <path
                  d={published(g)}
                  fill="none"
                  stroke={s.stroke}
                  stroke-width={s.w}
                  stroke-dasharray="0.1 4.5"
                  stroke-linecap="round"
                />
              {/each}
            {/if}
            {#each [{ stroke: ink.primary, w: 3.25 }, { stroke: color, w: 2 }] as s (s.w)}
              <path
                d={comparable(g)}
                fill="none"
                stroke={s.stroke}
                stroke-width={s.w}
                stroke-linejoin="round"
                stroke-linecap="round"
              />
            {/each}
            {#if p}
              <circle
                cx={xs(p.year)}
                cy={ys(p.index)}
                r={pointed === g ? 4.5 : 3}
                fill={color}
                stroke={ink.primary}
              />
            {/if}
            {#if below}
              {#each [firstYear, lastYear] as y (y)}
                <text
                  x={xs(y)}
                  y={PLOT_H + 13}
                  text-anchor={y === firstYear ? "start" : "end"}
                  class="text-[10px] tabular-nums"
                  fill={ink.secondary}>{y}</text
                >
              {/each}
            {/if}
          </g>
          {#if i % cols === 0}
            {#each yTicks as t (t)}
              <text
                x={-5}
                y={HEAD + ys(t)}
                dy="0.32em"
                text-anchor="end"
                class="text-[10px] tabular-nums"
                fill={ink.secondary}>{formatChange(t)}</text
              >
            {/each}
          {/if}
        </g>
      {/each}
    </svg>

    {#if tip && pointer}
      {@const left = pointer.x > width / 2}
      <Tip
        width={288}
        top={pointer.y + 16}
        left={left ? undefined : pointer.x + 14}
        right={left ? width - pointer.x + 14 : undefined}
      >
        <p class="font-semibold">{tip.g.name}</p>
        <p class="mt-1 tabular-nums">
          May {tip.p.year}: <span class="font-semibold">{formatJobs(tip.p.jobs)}</span> jobs, {formatChange(
            tip.p.index,
          )} on {firstYear}
        </p>
        {#if tip.prev}
          <p class="text-secondary tabular-nums">
            {formatChange(tip.p.jobs / tip.prev.jobs)} on May {tip.prev.year}
          </p>
        {/if}
        {#if tip.p.published !== tip.p.jobs && tip.g.moved}
          <p class="mt-1 text-secondary">
            Published as {formatJobs(tip.p.published)}: {tip.g.moved.what} were counted in {tip.g
              .moved.jobs > 0
              ? "another group"
              : "this group"} until {MOVED_IN}.
          </p>
        {/if}
        {#if tip.p.year === PANDEMIC}
          <p class="mt-1 text-secondary">May 2020: two months into the pandemic.</p>
        {:else if tip.p.year === NEW_ESTIMATOR}
          <p class="mt-1 text-secondary">
            May 2021: a new estimator and the full 2018 classification.
          </p>
        {/if}
      </Tip>
    {/if}
  {/if}
</div>
