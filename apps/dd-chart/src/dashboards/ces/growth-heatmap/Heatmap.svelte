<script lang="ts">
  import { chartFont } from "../../../font";
  import { change, ink } from "../../../palette";
  import { diverging, formatJobs, formatJobsChange, formatPercent } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import { formatGrowth, ordered, type Growth, type Industry, type Order } from "./model";

  let { growth, order }: { growth: Growth; order: Order } = $props();

  const SHRINK = change(-8);

  const ROW = 10;
  const HEAD = 16;
  const STRIP = 40;
  const AXIS = 16;
  const FONT = 10;

  let width = $state(0);
  const label = $derived(width < 760 ? 132 : 210);
  const right = $derived(width < 760 ? 38 : 46);
  const plot = $derived(Math.max(0, width - label - right));
  const col = $derived(plot / growth.years.length);

  // Rows in order, with a heading before each supersector when grouped.
  type Line =
    | { readonly kind: "head"; readonly y: number; readonly name: string }
    | {
        readonly kind: "row";
        readonly y: number;
        readonly industry: Industry;
        readonly at: number;
      };
  const layout = $derived.by(() => {
    const top = STRIP + AXIS + 4;
    let y = top;
    let at = 0;
    const lines: Line[] = [];
    // The white fields behind the cells: one for each run of rows, so headings stay on the ground.
    const fields: { readonly y: number; height: number }[] = [];
    let group = "";
    for (const industry of ordered(growth.industries, order)) {
      if (order === "supersector" && industry.supersector !== group) {
        group = industry.supersector;
        y += lines.length === 0 ? 0 : 6;
        lines.push({ kind: "head", y, name: group });
        y += HEAD;
      }
      if (lines.at(-1)?.kind !== "row") fields.push({ y, height: 0 });
      lines.push({ kind: "row", y, industry, at: at++ });
      y += ROW;
      const field = fields.at(-1);
      if (field !== undefined) field.height += ROW;
    }
    return { lines, fields, top, bottom: y, height: y + AXIS + 2 };
  });
  const rows = $derived(layout.lines.flatMap((line) => (line.kind === "row" ? [line] : [])));

  // Labels are cut to the room they have, measured in the chart font.
  let measure: CanvasRenderingContext2D | null | undefined;
  function fit(text: string, room: number, weight = 400): string {
    measure ??= document.createElement("canvas").getContext("2d");
    if (measure === null) return text;
    measure.font = `${String(weight)} ${String(FONT)}px ${chartFont()}`;
    if (measure.measureText(text).width <= room) return text;
    let cut = text.length;
    while (cut > 1 && measure.measureText(`${text.slice(0, cut).trimEnd()}…`).width > room) cut--;
    return `${text.slice(0, cut).trimEnd()}…`;
  }

  /** The hovered or keyboard-chosen cell: a row index into `rows`, a column index into years. */
  let active = $state<{ row: number; col: number } | undefined>();
  /** The hovered bar of the top strip, by column. */
  let bar = $state<number | undefined>();
  const cell = $derived.by(() => {
    if (active === undefined) return undefined;
    const line = rows[active.row];
    const year = growth.years[active.col];
    if (line === undefined || year === undefined) return undefined;
    return { line, year, x: label + active.col * col };
  });

  function onpointermove(e: PointerEvent) {
    const svg = e.currentTarget;
    if (!(svg instanceof SVGSVGElement)) return;
    const box = svg.getBoundingClientRect();
    const [x, y] = [e.clientX - box.left, e.clientY - box.top];
    const c = Math.floor((x - label) / col);
    if (c < 0 || c >= growth.years.length) {
      active = undefined;
      bar = undefined;
      return;
    }
    if (y < STRIP) {
      active = undefined;
      bar = c;
      return;
    }
    bar = undefined;
    const r = rows.findIndex((line) => y >= line.y && y < line.y + ROW);
    active = r < 0 ? undefined : { row: r, col: c };
  }

  function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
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
    const now = active ?? { row: 0, col: growth.years.length - 1 };
    active = {
      row: Math.max(0, Math.min(rows.length - 1, now.row + (active ? step[0] : 0))),
      col: Math.max(0, Math.min(growth.years.length - 1, now.col + (active ? step[1] : 0))),
    };
  }

  /** Round years, or only the hovered one while a column is pointed at. */
  const ticks = $derived.by(() => {
    const on = growth.years[bar ?? active?.col ?? -1];
    return on !== undefined
      ? [on]
      : growth.years.filter((y) => y % (col < 16 ? 10 : 5) === 0 || y === growth.years[0]);
  });
</script>

<div class="font-chart space-y-2">
  <Key label="Change in jobs from the year before:" />

  <div class="relative" bind:clientWidth={width}>
    {#if width > 0}
      <svg
        {width}
        height={layout.height}
        role="grid"
        aria-roledescription="heatmap"
        aria-label="Change in jobs from the year before, for each industry and year. Arrow keys move between cells."
        tabindex="0"
        class="block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
        {onpointermove}
        onpointerleave={() => {
          active = undefined;
          bar = undefined;
        }}
        {onkeydown}
        onblur={() => (active = undefined)}
      >
        <text x={label - 8} y={12} text-anchor="end" font-size={FONT} fill={ink.secondary}
          >{fit("Industries shrinking", label - 12)}</text
        >
        <text x={label - 8} y={STRIP - 1} text-anchor="end" font-size={FONT} fill={ink.secondary}
          >0</text
        >
        <text
          x={label - 8}
          y={STRIP / 2 + 3}
          text-anchor="end"
          font-size={FONT}
          fill={ink.secondary}>50%</text
        >
        <g class="on-white">
          <rect x={label} y={0} width={plot} height={STRIP} fill={ink.surface} />
          <line x1={label} x2={label + plot} y1={STRIP / 2} y2={STRIP / 2} stroke={ink.axis} />
          {#each growth.years as year, i (year)}
            {@const b = growth.breadth.get(year)}
            {#if b !== undefined && b.of > 0}
              {@const h = (b.shrank / b.of) * STRIP}
              <rect
                x={label + i * col + 1}
                y={STRIP - h}
                width={Math.max(1, col - 2)}
                height={h}
                fill={SHRINK}
                opacity={(bar ?? active?.col) === undefined || (bar ?? active?.col) === i
                  ? 1
                  : 0.55}
              />
            {/if}
          {/each}
        </g>

        {#each ticks as year (year)}
          {@const x = label + (year - (growth.years[0] ?? 0) + 0.5) * col}
          {@const weight = ticks.length === 1 ? 600 : 400}
          {@const fill = ticks.length === 1 ? ink.primary : ink.secondary}
          <text
            {x}
            y={STRIP + AXIS - 4}
            text-anchor="middle"
            font-size={FONT}
            font-weight={weight}
            {fill}>{year}</text
          >
          <text
            {x}
            y={layout.bottom + AXIS - 2}
            text-anchor="middle"
            font-size={FONT}
            font-weight={weight}
            {fill}>{year}</text
          >
        {/each}
        <text
          x={label + plot + right}
          y={STRIP + AXIS - 4}
          text-anchor="end"
          font-size={FONT}
          fill={ink.secondary}>{growth.first}–{String(growth.last).slice(2)}</text
        >

        {#each layout.fields as field (field.y)}
          <rect
            class="on-white"
            x={label - 1}
            y={field.y - 1}
            width={plot + 1}
            height={field.height + 1}
            fill={ink.surface}
          />
        {/each}
        {#each layout.lines as line (line.kind === "head" ? `h${line.name}` : line.industry.code)}
          {#if line.kind === "head"}
            <text x={0} y={line.y + HEAD - 5} font-size={FONT} font-weight="600" fill={ink.primary}
              >{fit(line.name, label + plot)}</text
            >
          {:else}
            {@const on = cell?.line === line}
            <text
              x={label - 6}
              y={line.y + ROW - 2}
              text-anchor="end"
              font-size={FONT}
              font-weight={on ? 600 : 400}
              fill={ink.primary}>{fit(line.industry.name, label - 8, on ? 600 : 400)}</text
            >
            {#each growth.years as year, i (year)}
              {@const c = line.industry.change.get(year)}
              {#if c !== undefined}
                <rect
                  x={label + i * col}
                  y={line.y}
                  width={Math.max(1, col - 1)}
                  height={ROW - 1}
                  fill={diverging(c)}
                />
              {/if}
            {/each}
            {#if line.industry.longRun !== undefined}
              <text
                x={label + plot + right}
                y={line.y + ROW - 2}
                text-anchor="end"
                font-size={FONT}
                font-weight={on ? 600 : 400}
                fill={ink.primary}
                class="tabular-nums">{formatGrowth(line.industry.longRun)}</text
              >
            {/if}
          {/if}
        {/each}
        {#if cell !== undefined}
          <rect
            class="on-white"
            x={cell.x - 0.5}
            y={cell.line.y - 0.5}
            width={col}
            height={ROW}
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
            pointer-events="none"
          />
        {/if}
      </svg>
    {/if}

    <p class="sr-only" role="status">
      {#if cell !== undefined}
        {@const c = cell.line.industry.change.get(cell.year)}
        {cell.line.industry.name}, {cell.year}: {c === undefined
          ? "no change published"
          : formatGrowth(c)}
      {/if}
    </p>
    {#if cell !== undefined}
      {@const ind = cell.line.industry}
      {@const c = ind.change.get(cell.year)}
      {@const now = ind.jobs.get(cell.year)}
      {@const before = ind.jobs.get(cell.year - 1)}
      <Tip
        title={ind.name}
        sub={ind.supersector}
        facts={[
          {
            label: `Jobs in ${String(cell.year)}`,
            value: now === undefined ? "not published" : formatJobs(now),
          },
          ...(c !== undefined && now !== undefined && before !== undefined
            ? [
                {
                  label: `vs ${String(cell.year - 1)}`,
                  value: `${formatGrowth(c)} (${formatJobsChange(now - before)})`,
                  strong: true,
                },
              ]
            : []),
          ...(ind.longRun === undefined
            ? []
            : [
                {
                  label: `${String(growth.first)}–${String(growth.last)}`,
                  value: formatGrowth(ind.longRun),
                },
              ]),
          {
            label: "Years shrinking",
            value: `${String(ind.shrinking)} of ${String(ind.change.size)}`,
          },
        ]}
        width="w-72"
        at={{
          left: Math.min(
            Math.max(0, cell.x + col + 8 - (cell.x > width / 2 ? 288 + col + 16 : 0)),
            width - 288,
          ),
          top: cell.line.y + ROW + 6,
        }}
      />
    {:else if bar !== undefined}
      {@const year = growth.years[bar]}
      {@const b = year === undefined ? undefined : growth.breadth.get(year)}
      {#if year !== undefined && b !== undefined}
        <Tip
          title={String(year)}
          note="{b.shrank} of {b.of} industries shrank ({formatPercent(b.shrank / b.of, 0)})"
          width="w-[200px]"
          at={{
            left:
              bar > growth.years.length / 2 ? label + bar * col - 206 : label + (bar + 1) * col + 6,
            top: 0,
          }}
        />
      {/if}
    {/if}
  </div>
</div>
