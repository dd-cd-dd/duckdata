<script lang="ts">
  // Every return on the register: a thin row for each firm and a column for each quarter, the firms
  // in three bands by how they use nil, under a strip of the returns of each quarter. LayerChart lays
  // the chart out and draws the year axis; the cells are three paths (one an outcome) on whole
  // pixels, and the pointer is read from the chart's own box, as a 2 px row is no target for a mark.
  import { scaleBand } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import { MISSING_QUARTER, OUTCOMES, quarterYear, type Outcome } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    formatQuarterMonths,
    plural,
    textWidth,
  } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import MissingQuarter from "../MissingQuarter.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { STACK, type Band, type Grid } from "./load";

  let { grid }: { grid: Grid } = $props();

  const KEY: readonly KeyItem[] = [
    {
      ...OUTCOMES.clients,
      gloss: "The return lists the clients the firm lobbied for, or was paid to, in the quarter",
    },
    {
      ...OUTCOMES.nil,
      gloss:
        "The firm declared that it made no communications which meet the definition of consultant lobbying in the quarter",
    },
    {
      ...OUTCOMES.blank,
      gloss: "The return has neither clients nor the nil sentence",
    },
    {
      label: "No return",
      colour: ink.axis,
      mark: "empty",
      gloss: "The firm shows no return for the quarter; the data does not say why",
    },
  ];

  /** The height of the strip, the space between two bands, and the lines of a band's label. */
  const STRIP = 40;
  const GAP = 14;
  const LINE = 14;
  /** The column of labels left of the plot, where the chart is wide enough for one. */
  const GUTTER = 148;
  /** How much taller the row under the pointer is drawn. */
  const LOUPE = 4;
  /** From a row to the middle of its tooltip, which stands clear of the row and of the finger on it. */
  const TIP = 84;

  let width = $state(0);
  /** A row a firm: 2 px, or 1 px where the chart is narrow and the bands and the strip do the reading. */
  const row = $derived(width >= 640 ? 2 : 1);
  /** Labels beside the strip and the bands, or, with no room for that, over them. */
  const beside = $derived(width >= 760);
  const pad = $derived({ left: beside ? GUTTER : 12, right: 14, top: 18, bottom: 24 });
  const plot = $derived(Math.max(0, width - pad.left - pad.right));
  const n = $derived(grid.columns.length);
  const first = $derived(grid.columns[0]?.quarter ?? 0);

  /** A column's left edge, on a whole pixel, and its width less the hairline that parts it from the next. */
  const xAt = (i: number): number => Math.round((i * plot) / n);
  const gap = $derived(plot / n >= 4 ? 1 : 0);
  const wide = (i: number): number => xAt(i + 1) - xAt(i) - gap;
  const centre = (i: number): number => xAt(i) + wide(i) / 2;
  const ys = (returns: number): number => STRIP - (returns / grid.peak) * STRIP;

  /** Where each band is drawn: its top, under the strip or the band before it, and its foot. */
  const bands = $derived.by(() => {
    let y = STRIP + (beside ? 12 : GAP + 2);
    return grid.bands.map((band) => {
      const top = y;
      y += band.firms * row + GAP;
      return { ...band, top, foot: top + band.firms * row };
    });
  });
  const bottom = $derived(bands.at(-1)?.foot ?? STRIP);
  const height = $derived(pad.top + bottom + pad.bottom);
  /** The top of row `r` of `grid.rows`. */
  const rowY = (r: number): number => {
    const band = bands.findLast((b) => r >= b.from) ?? bands[0];
    return band === undefined ? 0 : band.top + (r - band.from) * row;
  };
  /** The row at a height of the plot, or none in the space between bands. */
  const rowAt = (y: number): number | undefined => {
    const band = bands.find((b) => y >= b.top && y < b.foot);
    return band === undefined ? undefined : band.from + Math.floor((y - band.top) / row);
  };

  /** Every cell of an outcome as one path. */
  const cells = $derived.by(() => {
    const d: Record<Outcome, string[]> = { clients: [], nil: [], blank: [] };
    grid.rows.forEach((firm, r) => {
      const y = rowY(r);
      for (const [quarter, cell] of firm.cells) {
        const i = quarter - first;
        d[cell.outcome].push(
          `M${String(xAt(i))},${String(y)}h${String(wide(i))}v${String(row)}h${String(-wide(i))}z`,
        );
      }
    });
    return STACK.map((outcome) => ({
      outcome,
      fill: OUTCOMES[outcome].colour,
      d: d[outcome].join(""),
    }));
  });

  /** `text` in as few lines as `max` px allows, each about as long as the others. */
  function wrap(text: string, max: number): readonly string[] {
    const fill = (limit: number): readonly string[] =>
      text.split(" ").reduce<string[]>((lines, word) => {
        const last = lines.at(-1);
        return last !== undefined && textWidth(`${last} ${word}`) <= limit
          ? [...lines.slice(0, -1), `${last} ${word}`]
          : [...lines, word];
      }, []);
    const most = fill(max);
    for (let limit = textWidth(text) / most.length; limit < max; limit += 4) {
      const lines = fill(limit);
      if (lines.length === most.length) return lines;
    }
    return most;
  }
  /** A band's share of every nil return. */
  const ofNil = (band: Band): string =>
    `${formatPercentWhole(band.nil / grid.counts.nil)} of nil returns`;
  /** A band's one line where its label is over it: with its share of nil returns where that fits. */
  const over = (band: Band): string => {
    const short = `${plural(band.firms, "firm")}: ${band.rule}`;
    const full = `${short}, ${ofNil(band)}`;
    return textWidth(full) <= plot ? full : short;
  };
  /** A share for a tooltip: one decimal, and none on nothing or all of it. */
  const share = (part: number, total: number): string =>
    formatPercent(part / total, part === 0 || part === total ? 0 : 1);
  /** The outcomes as rows under a quarter's count of returns. */
  const SAYING = {
    clients: "Naming clients",
    nil: "Nil",
    blank: "Blank",
  } as const satisfies Record<Outcome, string>;

  /** The first and the last column of the strip say how many returns they are. */
  const ends = $derived([0, n - 1]);
  /** The quarters never published: 2023 Q2, and any other the data comes to lack. */
  const missing = $derived(grid.columns.flatMap((c, i) => (c.missing ? [{ ...c, i }] : [])));

  /** The cell under the pointer or chosen by the keyboard, or a column of the strip. */
  let active = $state<{ readonly row: number; readonly col: number }>();
  let bar = $state<number>();
  const column = $derived(bar ?? active?.col);
  const cell = $derived.by(() => {
    const firm = grid.rows[active?.row ?? -1];
    const at = grid.columns[active?.col ?? -1];
    if (active === undefined || firm === undefined || at === undefined) return undefined;
    const filed = firm.cells.get(at.quarter);
    const says =
      filed === undefined
        ? at.missing
          ? "Not published"
          : "No return"
        : filed.outcome === "clients"
          ? `${plural(filed.clients, "client")} named`
          : OUTCOMES[filed.outcome].label;
    const which =
      filed === undefined
        ? ""
        : filed.returns > 1
          ? `, ${plural(filed.returns, "return")}`
          : at.quarter === firm.first
            ? ", first return"
            : "";
    const rows: readonly TipRow[] = [
      {
        label: `${formatQuarter(at.quarter)}${which}`,
        value: says,
        ...(filed === undefined ? {} : { colour: OUTCOMES[filed.outcome].colour }),
      },
      { label: "Returns", value: formatCount(firm.returns) },
      {
        label: "Nil returns",
        value: `${formatCount(firm.nil)} (${share(firm.nil, firm.returns)})`,
      },
      { label: "Registered on", value: formatDay(firm.registered) },
      ...(firm.left === undefined ? [] : [{ label: "Left on", value: formatDay(firm.left) }]),
    ];
    return { firm, at, says, rows, ...active, y: rowY(active.row) };
  });
  const strip = $derived.by(() => {
    const c = grid.columns[bar ?? -1];
    if (bar === undefined || c === undefined) return undefined;
    const rows: readonly TipRow[] = c.missing
      ? [{ label: "Not published: no firm shows a return for it" }]
      : [
          { label: "Returns", value: formatCount(c.total) },
          ...STACK.filter((o) => c.counts[o] > 0).map((o) => ({
            label: SAYING[o],
            value: formatCount(c.counts[o]),
            colour: OUTCOMES[o].colour,
          })),
          { label: "Nil share", value: share(c.counts.nil, c.total) },
        ];
    return { c, i: bar, rows };
  });

  let box = $state<HTMLElement>();
  /** What was chosen before a touch began, to give back if the touch turns out to be a scroll. */
  let held: readonly [typeof active, typeof bar] = [undefined, undefined];
  const clear = () => ([active, bar] = [undefined, undefined]);

  /**
   * The cell or the column of the strip at the pointer. A finger keeps what it chose after it lifts,
   * and a drag that began sideways moves the choice with it, kept to the nearest column, as a thin
   * row is found by sliding and not by a tap.
   */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left - pad.left, e.clientY - bounds.top - pad.top];
    const at = Math.floor((x * n) / plot);
    const col = e.pointerType === "mouse" ? at : Math.max(0, Math.min(n - 1, at));
    const r = rowAt(y);
    const inside = col >= 0 && col < n;
    bar = inside && y >= -4 && y < STRIP + 4 ? col : undefined;
    active = inside && r !== undefined ? { row: r, col } : undefined;
  }
  function onpointerdown(e: PointerEvent) {
    held = [active, bar];
    point(e);
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) clear();
  }

  function onkeydown(e: KeyboardEvent) {
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
      PageUp: [-10, 0],
      PageDown: [10, 0],
    };
    if (e.key === "Escape" && (active !== undefined || bar !== undefined)) {
      clear();
      e.preventDefault();
      return;
    }
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    bar = undefined;
    active = {
      row: Math.max(0, Math.min(grid.rows.length - 1, (active?.row ?? 0) + (active ? step[0] : 0))),
      col: Math.max(0, Math.min(n - 1, (active?.col ?? n - 1) + (active ? step[1] : 0))),
    };
    // The chart is taller than most windows: the page follows the row, with room for its tooltip.
    if (box === undefined) return;
    const y = box.getBoundingClientRect().top + pad.top + rowY(active.row);
    const room = Math.min(TIP + 80, innerHeight / 3);
    const by = y < room ? y - room : y > innerHeight - room ? y - (innerHeight - room) : 0;
    if (by !== 0) scrollBy({ top: by, behavior: "instant" });
  }
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart space-y-3">
  <Key label="What the return says" items={KEY} />

  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    bind:clientWidth={width}
    role="application"
    aria-roledescription="heatmap"
    aria-label="What each firm's return says for each quarter, {formatQuarter(
      first,
    )} to {formatQuarter(first + n - 1)}: {grid.rows
      .length} rows of firms in three bands by how often they file nil, under the number of returns for each quarter. Arrow keys move between cells; the table view has every firm."
    tabindex="0"
    {onpointerdown}
    onpointermove={point}
    onpointercancel={() => ([active, bar] = held)}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") clear();
    }}
    {onkeydown}
    onblur={clear}
  >
    {#if width > 0}
      <Chart
        data={[...grid.columns]}
        x="quarter"
        xScale={scaleBand<number>()}
        xDomain={grid.columns.map((c) => c.quarter)}
        padding={pad}
      >
        <Svg>
          <!-- A year under its first quarter; every other year where they would touch. -->
          <Axis
            placement="bottom"
            rule
            ticks={grid.columns
              .map((c) => c.quarter)
              .filter((q) => q % 4 === 0 && (plot >= 520 || quarterYear(q) % 2 === 1))}
            format={(q: number) => String(quarterYear(q))}
            classes={{ tickLabel: "tick" }}
          />

          <!-- The strip: the returns for each quarter, stacked by what they say. -->
          {#if beside}
            <text x="-14" y={STRIP - 2} text-anchor="end" class="axis-title"
              >Returns per quarter</text
            >
          {:else}
            <text x="0" y="11" class="axis-title">Returns per quarter</text>
          {/if}
          <line x1="0" x2={plot} y1={STRIP + 0.5} y2={STRIP + 0.5} stroke={ink.axis} />
          {#each grid.columns as c, i (c.quarter)}
            {#each STACK as outcome, s (outcome)}
              {@const below = STACK.slice(0, s).reduce((sum, o) => sum + c.counts[o], 0)}
              {#if c.counts[outcome] > 0}
                <rect
                  x={xAt(i)}
                  y={ys(below + c.counts[outcome])}
                  width={wide(i)}
                  height={ys(below) - ys(below + c.counts[outcome])}
                  fill={OUTCOMES[outcome].colour}
                  opacity={column === undefined || column === i ? 1 : 0.5}
                />
              {/if}
            {/each}
          {/each}
          {#each ends as i (i)}
            {@const total = grid.columns[i]?.total ?? 0}
            <text
              x={centre(i)}
              y={ys(total) - 4}
              text-anchor="middle"
              class="mark-label tabular-nums"
              fill={ink.primary}>{formatCount(total)}</text
            >
          {/each}

          <!-- The grid, band by band. -->
          {#each cells as c (c.outcome)}
            <path d={c.d} fill={c.fill} shape-rendering="crispEdges" />
          {/each}
          {#each missing as m (m.quarter)}
            <MissingQuarter
              x={xAt(m.i)}
              width={wide(m.i)}
              height={bottom}
              label={m.quarter === MISSING_QUARTER}
              labelX={beside ? centre(m.i) : xAt(m.i + 1)}
              anchor={beside ? "middle" : "end"}
            />
          {/each}
          {#each bands as band (band.id)}
            {#if beside}
              {@const lines = wrap(band.rule, GUTTER - 30)}
              <line
                x1="-7.5"
                x2="-7.5"
                y1={band.top}
                y2={band.foot}
                stroke={ink.axis}
                stroke-width="1"
              />
              {#each [plural(band.firms, "firm"), ...lines, ofNil(band)] as line, l (l)}
                <text
                  x="-14"
                  y={band.top + 10 + l * LINE + (l > lines.length ? 2 : 0)}
                  text-anchor="end"
                  class="mark-label"
                  font-weight={l === 0 ? 600 : 400}
                  fill={l > lines.length ? ink.secondary : ink.primary}>{line}</text
                >
              {/each}
            {:else}
              <!-- Over the band, knocked out of the hatch it may meet. -->
              <text
                x="0"
                y={band.top - 4}
                class="mark-label"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke">{over(band)}</text
              >
            {/if}
          {/each}

          {#if cell !== undefined}
            <!-- The firm's row again, taller, with the pointed-at quarter framed. -->
            {@const y = cell.y - LOUPE / 2}
            <g pointer-events="none">
              <rect x="-1" y={y - 1} width={plot + 1} height={row + LOUPE + 2} fill={ink.surface} />
              {#each cell.firm.cells as [quarter, filed] (quarter)}
                <rect
                  x={xAt(quarter - first)}
                  {y}
                  width={wide(quarter - first)}
                  height={row + LOUPE}
                  fill={OUTCOMES[filed.outcome].colour}
                />
              {/each}
              <rect
                x="-0.5"
                y={y - 1.5}
                width={plot - gap + 1}
                height={row + LOUPE + 3}
                fill="none"
                stroke={ink.primary}
              />
              <rect
                x={xAt(cell.col) - 1}
                y={y - 3}
                width={wide(cell.col) + 2}
                height={row + LOUPE + 6}
                fill="none"
                stroke={ink.primary}
                stroke-width="2"
              />
            </g>
          {:else if strip !== undefined}
            <rect
              x={xAt(strip.i) - 0.5}
              y="-0.5"
              width={wide(strip.i) + 1}
              height={STRIP + 1}
              fill="none"
              stroke={ink.primary}
              pointer-events="none"
            />
          {/if}
        </Svg>
      </Chart>
    {/if}

    <p class="sr-only" role="status">
      {#if cell !== undefined}
        {cell.firm.name}, {formatQuarter(cell.at.quarter)}: {cell.says}
      {/if}
    </p>
    {#if cell !== undefined}
      <Tip
        x={pad.left + centre(cell.col)}
        y={pad.top + cell.y + (cell.y > bottom / 2 ? -TIP : TIP)}
        gap={wide(cell.col) / 2 + 10}
        {width}
        {height}
      >
        <TipRows title={cell.firm.short} rows={cell.rows} />
      </Tip>
    {:else if strip !== undefined}
      <Tip
        x={pad.left + centre(strip.i)}
        y={pad.top + STRIP / 2}
        gap={wide(strip.i) / 2 + 10}
        {width}
        {height}
      >
        <TipRows
          title={formatQuarter(strip.c.quarter)}
          sub={formatQuarterMonths(strip.c.quarter)}
          rows={strip.rows}
        />
      </Tip>
    {/if}
  </div>
</div>
