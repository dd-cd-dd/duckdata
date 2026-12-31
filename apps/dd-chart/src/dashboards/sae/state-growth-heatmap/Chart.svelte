<script lang="ts">
  import { TEXT } from "../../../font";
  import { ink } from "../../../palette";
  import { formatChange, formatCount, formatSignedCount, ordinal } from "../format";
  import Tip from "../Tip.svelte";
  import { pointing } from "../ui";
  import { fill, type Heatmap } from "./model";

  let { heatmap }: { heatmap: Heatmap } = $props();

  let width = $state(0);
  const id = $props.id();
  // The cell under the pointer or the keyboard's cursor, as row and column indexes.
  let active = $state.raw<{ readonly row: number; readonly col: number }>();

  const ROW = 13;
  const GAP = 6;
  const TOP = 20;
  const font = TEXT.tick;
  // Proportional names at about 0.46 em a character, then 8 px before the first column.
  const left = $derived(
    Math.ceil(8 + font * 0.46 * Math.max(...heatmap.states.map((s) => s.name.length))),
  );
  const step = $derived((width - left) / heatmap.years.length);
  const x = (col: number) => left + col * step;
  const rows = $derived(heatmap.states.map((s, i) => ({ ...s, y: TOP + i * ROW + s.group * GAP })));
  const height = $derived((rows.at(-1)?.y ?? TOP) + ROW + 2);
  // Decades, every second one on a phone.
  const ticks = $derived(
    heatmap.years.flatMap(({ year }, col) =>
      year % (width >= 640 ? 10 : 20) === 0 ? [{ year, at: x(col + 0.5) }] : [],
    ),
  );

  const at = $derived.by(() => {
    if (active === undefined) return undefined;
    const state = rows[active.row];
    const year = heatmap.years[active.col];
    if (state === undefined || year === undefined) return undefined;
    const cell = state.cells.get(year.year);
    return { ...active, state, year, cell, x: x(active.col), centre: x(active.col + 0.5) };
  });

  function key(e: KeyboardEvent) {
    const steps: Readonly<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    const by = steps[e.key];
    if (e.key === "Escape") active = undefined;
    if (by === undefined) return;
    e.preventDefault();
    const last = heatmap.years.length - 1;
    // The first press lands on the top row's latest year.
    active =
      at === undefined
        ? { row: 0, col: last }
        : {
            row: Math.max(0, Math.min(rows.length - 1, at.row + by[0])),
            col: Math.max(0, Math.min(last, at.col + by[1])),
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
        : `${id}-${at.state.fips}-${String(at.year.year)}`}
      tabindex="0"
      class="block touch-pan-y outline-none focus-visible:ring-2 focus-visible:ring-ink/30"
      {...pointing(
        (px, py) =>
          (active = {
            row: rows.findIndex(({ y }) => py >= y && py < y + ROW),
            col: Math.floor((px - left) / step),
          }),
        () => (active = undefined),
      )}
      onkeydown={key}
      onblur={() => (active = undefined)}
    >
      <!-- While a cell is active its year is the one label; ticks it would collide with step aside. -->
      {#each ticks as t (t.year)}
        {#if at === undefined || Math.abs(t.at - at.centre) >= font * 2.6}
          <text
            aria-hidden="true"
            x={t.at}
            y={TOP - 6}
            text-anchor="middle"
            class="tick"
            opacity={at === undefined ? 1 : 0.4}>{t.year}</text
          >
        {/if}
      {/each}
      {#if at !== undefined}
        <text
          aria-hidden="true"
          x={Math.min(at.centre, width - font * 1.2)}
          y={TOP - 6}
          text-anchor="middle"
          class="mark-label"
          font-weight="600"
          fill={ink.primary}>{at.year.year}</text
        >
      {/if}
      {#each rows as { fips, name, cells, y }, row (fips)}
        <!-- The white field starts with the state's first year, so no figure is not no change. -->
        {@const field = x(heatmap.years.findIndex(({ year }) => cells.has(year))) - 1}
        <text
          aria-hidden="true"
          x={left - 8}
          y={y + ROW / 2}
          dy="0.35em"
          text-anchor="end"
          class="mark-label"
          font-weight={at?.row === row ? 600 : 400}
          fill={ink.primary}>{name}</text
        >
        <g role="row" aria-label={name}>
          <rect
            class="on-white"
            x={field}
            y={y - 1}
            width={width - field}
            height={ROW + 1}
            fill={ink.surface}
          />
          {#each heatmap.years as { year }, col (year)}
            {@const cell = cells.get(year)}
            {#if cell !== undefined}
              <rect
                role="gridcell"
                id="{id}-{fips}-{year}"
                aria-label="{name}, {year}: {formatChange(cell.growth)}"
                x={x(col)}
                {y}
                width={step < 6 ? step : step - 1}
                height={ROW - 1}
                fill={fill(cell.growth)}
              />
            {/if}
          {/each}
        </g>
      {/each}
      {#if at !== undefined}
        <!-- Black with a white edge outside it, to show on every cell; where there is no cell, ink and
             an edge that is lost in the background. -->
        <g class={at.cell === undefined ? "" : "on-white"} fill="none" pointer-events="none">
          {#each [{ stroke: ink.surface, out: 1.75, w: 1 }, { stroke: ink.primary, out: 0.5, w: 1.5 }] as line (line.w)}
            <rect
              x={at.x - line.out}
              y={at.state.y - line.out}
              width={step - 1 + 2 * line.out}
              height={ROW - 1 + 2 * line.out}
              stroke={line.stroke}
              stroke-width={line.w}
            />
          {/each}
        </g>
      {/if}
    </svg>
    {#if at !== undefined}
      {@const { cell, state, year } = at}
      {@const states = String(year.ranked.length)}
      <Tip
        x={at.centre}
        gap={step / 2 + 10}
        top={state.y - 12}
        title="{state.name} · {year.year}"
        sub={cell === undefined ? "No total nonfarm figure for this year or the one before." : ""}
        facts={cell === undefined
          ? []
          : [
              { label: "Growth", value: formatChange(cell.growth), strong: true },
              { label: "Jobs", value: formatCount(cell.jobs) },
              { label: "Change", value: formatSignedCount(cell.change) },
              { label: "Rank", value: `${ordinal(year.ranked.indexOf(cell) + 1)} of ${states}` },
              { label: "Median state", value: formatChange(year.median) },
              { label: "Losing jobs", value: `${String(year.falling)} of ${states}` },
            ]}
      />
    {/if}
  {/if}
</div>
