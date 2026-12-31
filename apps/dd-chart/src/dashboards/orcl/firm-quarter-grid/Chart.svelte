<script lang="ts">
  // Every return on the register: a thin row for each firm and a column for each quarter, the firms
  // in three bands by how they use nil, under a strip of the returns of each quarter. LayerChart lays
  // the chart out and draws the year axis; the cells are three paths (one an outcome) on whole
  // pixels, and the pointer is read from the chart's own box, as a 2 px row is no target for a mark.
  import { scaleBand } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import { MISSING_QUARTER, OUTCOMES, quarterYear } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    formatQuarterMonths,
    plural,
  } from "../format";
  import Key, { type KeyItem } from "../Key.svelte";
  import MissingQuarter from "../MissingQuarter.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { STACK, type Grid } from "./load";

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
    { ...OUTCOMES.blank, gloss: "The return has neither clients nor the nil sentence" },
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
  /** How much taller the row under the pointer is drawn. */
  const LOUPE = 4;
  /** From a row to the middle of its tooltip, which stands clear of the row and of the finger on it. */
  const TIP = 84;

  let width = $state(0);
  /** A row a firm: 2 px, or 1 px where the chart is narrow and the bands and the strip do the reading. */
  const row = $derived(width >= 640 ? 2 : 1);
  /** Labels beside the strip and the bands, or, with no room for that, over them. */
  const beside = $derived(width >= 760);
  const pad = $derived({ left: beside ? 164 : 12, right: 14, top: 18, bottom: 24 });
  const plot = $derived(Math.max(0, width - pad.left - pad.right));
  const n = $derived(grid.columns.length);
  const peak = $derived(Math.max(...grid.columns.map((c) => c.total)));

  /** A column's left edge, on a whole pixel, and its width less the hairline that parts it from the next. */
  const xAt = (i: number): number => Math.round((i * plot) / n);
  const gap = $derived(plot / n >= 4 ? 1 : 0);
  const wide = (i: number): number => xAt(i + 1) - xAt(i) - gap;
  const centre = (i: number): number => xAt(i) + wide(i) / 2;
  const ys = (returns: number): number => STRIP - (returns / peak) * STRIP;
  /** The top of row `r` of `grid.rows`, which is in band `band`. */
  const yAt = (r: number, band: number): number =>
    STRIP + (beside ? 12 : GAP + 2) + r * row + band * GAP;
  const bottom = $derived(yAt(grid.rows.length, grid.bands.length - 1));
  const height = $derived(pad.top + bottom + pad.bottom);

  /** Every cell of an outcome as one path. */
  const cells = $derived.by(() => {
    const d = { clients: "", nil: "", blank: "" };
    grid.rows.forEach((firm, r) => {
      for (const [quarter, { outcome }] of firm.cells) {
        const i = quarter - grid.from;
        d[outcome] +=
          `M${String(xAt(i))},${String(yAt(r, firm.band))}h${String(wide(i))}v${String(row)}h${String(-wide(i))}z`;
      }
    });
    return d;
  });

  /** The cell under the pointer or chosen by the keyboard: row −1 is the strip. */
  let active = $state<{ readonly row: number; readonly col: number }>();
  const tip = $derived.by(() => {
    const at = grid.columns[active?.col ?? -1];
    if (active === undefined || at === undefined) return undefined;
    const { col } = active;
    const quarter = formatQuarter(at.quarter);
    const filer = grid.rows[active.row];
    if (filer === undefined) {
      const says = at.total === 0 ? "Not published" : plural(at.total, "return");
      const rows: readonly TipRow[] =
        at.total === 0
          ? [{ label: "Not published: no firm shows a return for it" }]
          : [
              { label: "Returns", value: formatCount(at.total) },
              ...STACK.filter((o) => at.counts[o] > 0).map((o) => ({
                ...OUTCOMES[o],
                value: formatCount(at.counts[o]),
              })),
              { label: "Nil share", value: formatPercent(at.counts.nil / at.total) },
            ];
      const sub = formatQuarterMonths(at.quarter);
      return { col, filer, y: STRIP / 2, title: quarter, sub, says, rows };
    }
    const { firm, returns, nil } = filer;
    const cell = filer.cells.get(at.quarter);
    const says =
      cell === undefined
        ? at.total === 0
          ? "Not published"
          : "No return"
        : cell.clients > 0
          ? `${plural(cell.clients, "client")} named`
          : OUTCOMES[cell.outcome].label;
    const rows: readonly TipRow[] = [
      {
        label: `${at.quarter === filer.first ? "First return" : "This quarter"}${(cell?.returns ?? 0) > 1 ? ", shown twice" : ""}`,
        value: says,
        ...(cell && { colour: OUTCOMES[cell.outcome].colour }),
      },
      { label: "All its returns", value: formatCount(returns) },
      { label: "Nil returns", value: `${formatCount(nil)} (${formatPercent(nil / returns)})` },
      ...(firm.registered === undefined
        ? []
        : [{ label: "Registered on", value: formatDay(firm.registered) }]),
      ...(firm.left && firm.ceased !== undefined
        ? [{ label: "Left on", value: formatDay(firm.ceased) }]
        : []),
    ];
    const y = yAt(active.row, filer.band);
    return { col, filer, y, title: firm.short, sub: quarter, says, rows };
  });

  let box = $state<HTMLElement>();
  /** What was chosen before a touch began, to give back if the touch turns out to be a scroll. */
  let held: typeof active;
  const clear = () => (active = undefined);
  const within = (v: number, low: number, high: number): number => Math.max(low, Math.min(high, v));

  /**
   * The cell or the column of the strip at the pointer. A finger keeps what it chose after it lifts,
   * and a drag that began sideways moves the choice with it, kept to the nearest column, as a thin
   * row is found by sliding and not by a tap.
   */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const y = e.clientY - bounds.top - pad.top;
    const at = Math.floor(((e.clientX - bounds.left - pad.left) * n) / plot);
    const col = e.pointerType === "mouse" ? at : within(at, 0, n - 1);
    const r = grid.rows.findIndex(({ band }, i) => y >= yAt(i, band) && y < yAt(i, band) + row);
    active = r >= 0 || (y >= -4 && y < STRIP + 4) ? { row: r, col } : undefined;
  }

  const STEPS: Partial<Record<string, readonly [rows: number, columns: number]>> = {
    ArrowUp: [-1, 0],
    ArrowDown: [1, 0],
    ArrowLeft: [0, -1],
    ArrowRight: [0, 1],
    PageUp: [-10, 0],
    PageDown: [10, 0],
  };
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") clear();
    const step = STEPS[e.key];
    if (step === undefined || box === undefined) return;
    e.preventDefault();
    active =
      active === undefined
        ? { row: 0, col: n - 1 }
        : {
            row: within(active.row + step[0], -1, grid.rows.length - 1),
            col: within(active.col + step[1], 0, n - 1),
          };
    // The chart is taller than most windows: the page follows the row, with room for its tooltip.
    const y = box.getBoundingClientRect().top + pad.top + (tip?.y ?? 0);
    const room = Math.min(TIP + 80, innerHeight / 3);
    scrollBy({ top: y - within(y, room, innerHeight - room), behavior: "instant" });
  }
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document
  onpointerdown={(e: PointerEvent) => {
    if (!(e.target instanceof Node && box?.contains(e.target))) clear();
  }}
/>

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
    aria-label="What each firm's return says for each quarter: {grid.rows
      .length} rows of firms in three bands by how often they file nil, under the number of returns for each quarter. Arrow keys move between cells; the table view has every firm."
    tabindex="0"
    onpointerdown={(e) => {
      held = active;
      point(e);
    }}
    onpointermove={point}
    onpointercancel={() => (active = held)}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") clear();
    }}
    {onkeydown}
    onblur={clear}
  >
    {#if width > 0}
      <Chart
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
          <text
            x={beside ? -14 : 0}
            y={beside ? STRIP - 2 : 11}
            text-anchor={beside ? "end" : "start"}
            class="axis-title">Returns per quarter</text
          >
          <line x1="0" x2={plot} y1={STRIP + 0.5} y2={STRIP + 0.5} stroke={ink.axis} />
          {#each grid.columns as c, i (c.quarter)}
            {#each STACK as outcome, s (outcome)}
              {@const below = STACK.slice(0, s).reduce((sum, o) => sum + c.counts[o], 0)}
              <rect
                x={xAt(i)}
                y={ys(below + c.counts[outcome])}
                width={wide(i)}
                height={ys(below) - ys(below + c.counts[outcome])}
                fill={OUTCOMES[outcome].colour}
                opacity={tip === undefined || tip.col === i ? 1 : 0.5}
              />
            {/each}
            {#if i === 0 || i === n - 1}
              <text
                x={centre(i)}
                y={ys(c.total) - 4}
                text-anchor="middle"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(c.total)}</text
              >
            {/if}
          {/each}

          <!-- The grid, band by band. -->
          {#each STACK as outcome (outcome)}
            <path d={cells[outcome]} fill={OUTCOMES[outcome].colour} shape-rendering="crispEdges" />
          {/each}
          {#each grid.columns as c, i (c.quarter)}
            {#if c.total === 0}
              <MissingQuarter
                x={xAt(i)}
                width={wide(i)}
                height={bottom}
                label={c.quarter === MISSING_QUARTER}
                labelX={beside ? centre(i) : xAt(i + 1)}
                anchor={beside ? "middle" : "end"}
              />
            {/if}
          {/each}
          {#each grid.bands as band, b (band.rule)}
            {@const top = yAt(band.from, b)}
            {@const firms = plural(band.firms, "firm")}
            {@const share = `${formatPercentWhole(band.nil / grid.counts.nil)} of nil returns`}
            {#if beside}
              <line x1="-7.5" x2="-7.5" y1={top} y2={top + band.firms * row} stroke={ink.axis} />
              {#each [firms, band.rule, share] as line, l (l)}
                <text
                  x="-14"
                  y={top + 10 + l * LINE}
                  text-anchor="end"
                  class="mark-label"
                  font-weight={l === 0 ? 600 : 400}
                  fill={l === 2 ? ink.secondary : ink.primary}>{line}</text
                >
              {/each}
            {:else}
              <!-- Over the band, knocked out of the hatch it may meet. -->
              <text
                x="0"
                y={top - 4}
                class="mark-label"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke">{firms}: {band.rule}, {share}</text
              >
            {/if}
          {/each}

          {#if tip?.filer !== undefined}
            <!-- The firm's row again, taller, with the pointed-at quarter framed. -->
            {@const y = tip.y - LOUPE / 2}
            <g pointer-events="none">
              <rect x="-1" y={y - 1} width={plot + 1} height={row + LOUPE + 2} fill={ink.surface} />
              {#each tip.filer.cells as [quarter, cell] (quarter)}
                <rect
                  x={xAt(quarter - grid.from)}
                  {y}
                  width={wide(quarter - grid.from)}
                  height={row + LOUPE}
                  fill={OUTCOMES[cell.outcome].colour}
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
                x={xAt(tip.col) - 1}
                y={y - 3}
                width={wide(tip.col) + 2}
                height={row + LOUPE + 6}
                fill="none"
                stroke={ink.primary}
                stroke-width="2"
              />
            </g>
          {:else if tip !== undefined}
            <rect
              x={xAt(tip.col) - 0.5}
              y="-0.5"
              width={wide(tip.col) + 1}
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
      {#if tip !== undefined}
        {tip.title}, {tip.sub}: {tip.says}
      {/if}
    </p>
    {#if tip !== undefined}
      <Tip
        x={pad.left + centre(tip.col)}
        y={pad.top + tip.y + (tip.filer === undefined ? 0 : tip.y > bottom / 2 ? -TIP : TIP)}
        gap={wide(tip.col) / 2 + 10}
        {width}
        {height}
      >
        <TipRows title={tip.title} sub={tip.sub} rows={tip.rows} />
      </Tip>
    {/if}
  </div>
</div>
