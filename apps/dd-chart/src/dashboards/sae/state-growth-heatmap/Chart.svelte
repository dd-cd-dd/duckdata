<script lang="ts">
  import { ink } from "../../../palette";
  import { formatChange, formatCount, formatSignedCount, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { beside } from "../ui";
  import { fill, type Heatmap, type State } from "./model";

  let { heatmap }: { heatmap: Heatmap } = $props();

  let width = $state(0);
  const id = $props.id();
  // The cell under the pointer or the keyboard's cursor, as row and column indexes.
  let active = $state.raw<{ readonly row: number; readonly col: number }>();

  const ROW = 11;
  const GAP = 6;
  const TOP = 20;
  const wide = $derived(width >= 640);
  const font = $derived(wide ? 11 : 10);
  // Proportional names at about 0.55 em a character, then 8 px before the first column.
  const left = $derived(
    Math.ceil(8 + font * 0.55 * Math.max(...heatmap.states.map((s) => s.name.length))),
  );
  const col = $derived(Math.max(1, (width - left) / heatmap.years.length));
  const tops = $derived(heatmap.states.map((s, i) => TOP + i * ROW + s.group * GAP));
  const height = $derived((tops.at(-1) ?? TOP) + ROW + 2);
  const x = (i: number) => left + i * col;
  // Decades centred on their column, and the latest year flush with the right edge where it clears
  // the last decade's label (labels are four digits, about 2.4 em).
  const ticks = $derived(
    heatmap.years.flatMap((y, i) => {
      const last = i === heatmap.years.length - 1;
      if (y.year % 10 === 0) return [{ year: y.year, at: x(i) + col / 2, anchor: "middle" }];
      if (last && (y.year % 10) * col + col / 2 >= font * 3.6 + 4)
        return [{ year: y.year, at: x(i) + col, anchor: "end" }];
      return [];
    }),
  );

  /** Where a state's published years start, if after the chart's first year: its blank run. */
  const start = (s: State): number => heatmap.years.findIndex((y) => s.cells.has(y.year));

  const at = $derived.by(() => {
    if (active === undefined) return undefined;
    const state = heatmap.states[active.row];
    const year = heatmap.years[active.col];
    if (state === undefined || year === undefined) return undefined;
    return { state, year, cell: state.cells.get(year.year), ...active };
  });

  function point(e: PointerEvent) {
    const box = (
      e.currentTarget instanceof Element ? e.currentTarget : null
    )?.getBoundingClientRect();
    if (box === undefined) return;
    const [px, py] = [e.clientX - box.left, e.clientY - box.top];
    const c = Math.floor((px - left) / col);
    const r = tops.findIndex((t) => py >= t && py < t + ROW);
    active = c >= 0 && c < heatmap.years.length && r >= 0 ? { row: r, col: c } : undefined;
  }

  function key(e: KeyboardEvent) {
    const steps: Readonly<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    if (e.key === "Escape" && active !== undefined) {
      active = undefined;
      e.preventDefault();
      return;
    }
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const now = active ?? { row: 0, col: heatmap.years.length - 1 };
    active = {
      row: Math.max(0, Math.min(heatmap.states.length - 1, now.row + step[0])),
      col: Math.max(0, Math.min(heatmap.years.length - 1, now.col + step[1])),
    };
  }
</script>

<div class="font-chart relative" bind:clientWidth={width}>
  {#if width > 0}
    <svg
      {width}
      {height}
      role="grid"
      aria-label="Year-over-year job growth, one row per state and one column per year: arrow keys move between cells, Esc leaves"
      aria-activedescendant={at?.cell === undefined
        ? undefined
        : `${id}-${String(at.row)}-${String(at.col)}`}
      tabindex="0"
      class="block outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
      onpointermove={point}
      onpointerleave={() => (active = undefined)}
      onkeydown={key}
      onblur={() => (active = undefined)}
    >
      <!-- While a cell is active its year is the one label; ticks it would collide with step aside. -->
      {#each ticks as t (t.year)}
        {@const near = at !== undefined && Math.abs(t.at - (x(at.col) + col / 2)) < font * 2.6}
        {#if at?.year.year !== t.year}
          <text
            aria-hidden="true"
            x={t.at}
            y={TOP - 6}
            text-anchor={t.anchor}
            font-size={font}
            fill={ink.secondary}
            opacity={near ? 0 : at === undefined ? 1 : 0.4}>{t.year}</text
          >
        {/if}
      {/each}
      {#if at !== undefined}
        <text
          aria-hidden="true"
          x={Math.min(x(at.col) + col / 2, width - font * 1.2)}
          y={TOP - 6}
          text-anchor="middle"
          font-size={font}
          font-weight="600"
          fill={ink.primary}>{at.year.year}</text
        >
      {/if}
      {#each heatmap.states as state, r (state.fips)}
        {@const y = tops[r] ?? 0}
        {@const s = start(state)}
        <text
          aria-hidden="true"
          x={left - 8}
          y={y + ROW / 2}
          dy="0.35em"
          text-anchor="end"
          font-size={font}
          font-weight={at?.row === r ? 600 : 400}
          fill={ink.primary}>{state.name}</text
        >
        {#if s > 0 && s * col >= font * 5}
          <text
            aria-hidden="true"
            x={x(s) - 4}
            y={y + ROW / 2}
            dy="0.35em"
            text-anchor="end"
            font-size={font - 1}
            fill={ink.secondary}>from {heatmap.years[s]?.year}</text
          >
        {/if}
        <g role="row" aria-label={state.name}>
          <!-- The white field starts with the state's first year, so no figure is not no change. -->
          <rect
            class="on-white"
            x={x(Math.max(0, s)) - 1}
            y={y - 1}
            width={width - x(Math.max(0, s)) + 1}
            height={ROW + 1}
            fill={ink.surface}
          />
          {#each heatmap.years as year, c (year.year)}
            {@const cell = state.cells.get(year.year)}
            {#if cell !== undefined}
              <rect
                role="gridcell"
                id="{id}-{r}-{c}"
                aria-label="{state.name}, {year.year}: {formatChange(cell.growth)}"
                x={x(c)}
                {y}
                width={col < 6 ? col : col - 1}
                height={ROW - 1}
                fill={fill(cell.growth)}
              />
            {/if}
          {/each}
        </g>
      {/each}
      {#if at !== undefined}
        <!-- Black with a white edge outside it, as the ramp's ends are nearly black; black alone where there is no cell. -->
        <g class={at.cell === undefined ? undefined : "on-white"} fill="none" pointer-events="none">
          {#each at.cell === undefined ? [{ stroke: ink.primary, out: 0.5, w: 1.5 }] : [{ stroke: ink.surface, out: 1.75, w: 1 }, { stroke: ink.primary, out: 0.5, w: 1.5 }] as line (line.w)}
            <rect
              x={x(at.col) - line.out}
              y={(tops[at.row] ?? 0) - line.out}
              width={col - 1 + 2 * line.out}
              height={ROW - 1 + 2 * line.out}
              stroke={line.stroke}
              stroke-width={line.w}
            />
          {/each}
        </g>
      {/if}
    </svg>
    {#if at !== undefined}
      {@const { cell, year } = at}
      <Tip
        {...beside(x(at.col) + col / 2, width, col / 2 + 10)}
        top={Math.max(0, Math.min(height - 150, (tops[at.row] ?? 0) - 12))}
        title="{at.state.name} · {year.year}"
        sub={cell === undefined ? "No total nonfarm figure for this year or the one before." : ""}
        facts={cell === undefined
          ? []
          : [
              { label: "Growth", value: formatChange(cell.growth), strong: true },
              { label: "Jobs", value: formatCount(cell.jobs) },
              { label: "Change", value: formatSignedCount(cell.change) },
              { label: "Rank", value: `${ordinal(cell.rank)} of ${String(year.units)}` },
              { label: "Median state", value: formatChange(year.median) },
              { label: "Losing jobs", value: `${String(year.falling)} of ${String(year.units)}` },
            ]}
      />
    {/if}
  {/if}
</div>
