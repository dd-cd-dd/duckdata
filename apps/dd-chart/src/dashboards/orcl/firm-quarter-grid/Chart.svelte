<script lang="ts">
  // The register as it stands, one 2 px row a firm and one column a quarter, under a strip of the
  // firms filing in each quarter. LayerChart lays the chart out and draws the year axis; the cells
  // are three paths (one an outcome) on whole pixels, and the pointer is read from the chart's box.
  import { scaleBand } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import {
    FIRST_QUARTER,
    OUTCOMES,
    STATUSES,
    quarterStart,
    quarterYear,
    toDate,
    type Outcome,
  } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatQuarter,
    formatQuarterMonths,
    formatShare,
    plural,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import { STACK, nilShare, ordered, type Grid, type Order } from "./load";

  let { grid, order }: { grid: Grid; order: Order } = $props();
  /** Names the hatch of the unpublished quarter, apart from any other chart's on the page. */
  const hatch = $props.id();

  const ROW = 2;
  const STRIP = 48;
  /** A line of the notes between the strip and the grid. */
  const LINE = 15;
  const PAD = { left: 40, right: 14, top: 24, bottom: 26 };
  /** How much taller the row under the pointer is drawn. */
  const LOUPE = 4;
  /**
   * From a row to the middle of its tooltip, which stands clear of the row and of the finger on it:
   * under it, or over it in the lower half. A note in the tooltip adds a line or two of 16 px.
   */
  const TIP = 82;

  let width = $state(0);
  const plot = $derived(Math.max(0, width - PAD.left - PAD.right));
  const n = $derived(grid.columns.length);
  const first = $derived(grid.columns[0]?.quarter ?? 0);
  const rows = $derived(ordered(grid.firms, order));
  /** A column's left edge, on a whole pixel, and its width less the hairline that parts it from the next. */
  const xAt = (i: number): number => Math.round((i * plot) / n);
  const gap = $derived(plot / n >= 4 ? 1 : 0);
  const wide = (i: number): number => xAt(i + 1) - xAt(i) - gap;
  const centre = (i: number): number => xAt(i) + wide(i) / 2;
  const ys = (firms: number): number => STRIP - (firms / grid.peak.total) * STRIP;

  const month = new Intl.DateTimeFormat("en-GB", { month: "long", timeZone: "UTC" });
  /** "April to June 2023". */
  const months = (quarter: number): string =>
    `${month.format(toDate(quarterStart(quarter)))} to ${month.format(toDate(quarterStart(quarter + 1) - 1))} ${String(quarterYear(quarter))}`;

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
  const widest = (lines: readonly string[]): number => Math.max(...lines.map(textWidth));

  const TITLE = { first: "Firms, by first return", nil: "Firms, by nil share" } as const;

  /**
   * The notes over the grid: the unpublished quarter, the columns where rows end and the y axis's
   * title, each on the lowest line it has to itself, clear of the next note by 24 px so that two
   * never read as one sentence. Line 0 is the one next to the grid.
   */
  const band = $derived.by(() => {
    const taken: { readonly x0: number; readonly x1: number }[][] = [];
    const claim = (x0: number, x1: number, count: number): number => {
      const clear = (line: number): boolean =>
        (taken[line] ?? []).every((t) => x1 + 24 <= t.x0 || t.x1 + 24 <= x0);
      let base = 0;
      while (!Array.from({ length: count }, (_, i) => clear(base + i)).every(Boolean)) base++;
      for (let i = 0; i < count; i++) (taken[base + i] ??= []).push({ x0, x1 });
      return base;
    };
    const unpublished = grid.columns.flatMap((c, i) => {
      if (!c.missing) return [];
      const lines = wrap(`${months(c.quarter)}: on no profile`, Math.max(90, xAt(i + 1)));
      return [
        {
          i,
          lines,
          line: claim(xAt(i + 1) - widest(lines), xAt(i + 1), lines.length),
        },
      ];
    });
    const ends = wrap(
      `no row ends before ${formatQuarter(grid.earliestEnd)}: earlier leavers were removed`,
      Math.max(150, plot * 0.62),
    );
    const endsLine = claim(plot - widest(ends), plot, ends.length);
    // The title is semibold and two px larger than the text `textWidth` measures.
    const titleLine = claim(-PAD.left, -PAD.left + textWidth(TITLE[order]) * 1.25, 1);
    return { unpublished, ends, endsLine, titleLine, lines: taken.length };
  });
  const top = $derived(STRIP + 12 + band.lines * LINE + 11);
  const bottom = $derived(top + rows.length * ROW);
  const height = $derived(PAD.top + bottom + PAD.bottom);
  /** The baseline of a line of the band. */
  const lineY = (line: number): number => top - 13 - line * LINE;
  const rowY = (r: number): number => top + r * ROW;

  /**
   * Every cell of an outcome as one path, and with them the cells of the unpublished quarter in the
   * rows of the firms that have returns on both sides of it. Those are hatched, as a tint alone is
   * lost on a dark figure.
   */
  const cells = $derived.by(() => {
    const d: Record<Outcome | "unpublished", string[]> = {
      clients: [],
      nil: [],
      blank: [],
      unpublished: [],
    };
    const box = (i: number, r: number): string =>
      `M${String(xAt(i))},${String(rowY(r))}h${String(wide(i))}v${String(ROW)}h${String(-wide(i))}z`;
    rows.forEach((firm, r) => {
      for (const [quarter, cell] of firm.cells) d[cell.state].push(box(quarter - first, r));
      for (const c of grid.columns)
        if (c.missing && firm.first < c.quarter && c.quarter < firm.last)
          d.unpublished.push(box(c.quarter - first, r));
    });
    return [
      ...STACK.map((outcome) => ({ key: outcome, fill: OUTCOMES[outcome].colour, d: d[outcome] })),
      { key: "unpublished", fill: `url(#${hatch})`, d: d.unpublished },
    ].map((path) => ({ ...path, d: path.d.join("") }));
  });

  /**
   * The y axis: the year of first return where each year's firms begin, or the share of nil returns
   * where it falls to each quarter of the scale. A label hangs under its tick, so it needs 14 px.
   */
  const marks = $derived.by(() => {
    const starts =
      order === "first"
        ? rows.flatMap((firm, r) => {
            const before = rows[r - 1];
            return before === undefined || quarterYear(before.first) !== quarterYear(firm.first)
              ? [{ r, text: String(quarterYear(firm.first)) }]
              : [];
          })
        : [1, 0.75, 0.5, 0.25, 0].flatMap((share) => {
            const r = rows.findIndex((firm) => nilShare(firm) <= share);
            return r < 0 ? [] : [{ r, text: formatPercent(share, 0) }];
          });
    return starts.filter(
      (mark, i) => (starts[i + 1]?.r ?? rows.length) - mark.r >= 7 || i === starts.length - 1,
    );
  });

  /**
   * Notes inside the grid, each in the blank to the left of the rows it is about: the largest step
   * of the staircase, or the firms at either end of the order by nil share.
   */
  interface Aside {
    readonly lines: readonly string[];
    /** Where the lines end, and the baseline of the first. */
    readonly x: number;
    readonly y: number;
    /** A bracket down the rows the note counts. */
    readonly rule?: { readonly x: number; readonly y0: number; readonly y1: number };
  }
  const asides = $derived.by((): readonly Aside[] => {
    const blank = (r: number): number => xAt((rows[r]?.first ?? first) - first);
    /** `text` as high as it can go in rows a to b, which start later the lower they are. */
    const tuck = (text: string, a: number, b: number): readonly Aside[] => {
      for (let r = a; r < b; r++) {
        if (blank(r) < 80) continue;
        const lines = wrap(text, blank(r) - 16);
        if ((r - a) * ROW + lines.length * LINE + 2 <= (b - a) * ROW)
          return [{ lines, x: blank(r) - 8, y: rowY(r) + 12 }];
      }
      return [];
    };
    if (order === "nil") {
      const [all, none] = [
        rows.findLastIndex((firm) => nilShare(firm) === 1) + 1,
        rows.findIndex((firm) => nilShare(firm) === 0),
      ];
      // A firm with one return, nil as a first return mostly is, is all nil too.
      const few = rows.filter((firm) => nilShare(firm) === 1 && firm.filed <= 2).length;
      const every = `${plural(all, "firm")}: every return nil`;
      const long = tuck(`${every}, ${formatCount(few)} of them with only one or two`, 0, all);
      return [
        ...(few > 0 && long.length > 0 ? long : tuck(every, 0, all)),
        ...(none < 0
          ? []
          : tuck(`${plural(rows.length - none, "firm")}: never a nil return`, none, rows.length)),
      ];
    }
    const [a, b] = [
      rows.findIndex((firm) => firm.first === grid.step.quarter),
      rows.findLastIndex((firm) => firm.first === grid.step.quarter) + 1,
    ];
    // The newest steps still hold the firms that left; every older one has lost its own.
    const lines = wrap(
      `${formatCount(grid.step.firms)} first returns${
        grid.step.ceased > 0
          ? `, ${formatCount(grid.step.ceased)} by firms that have since ceased; older steps have lost such firms`
          : ""
      }`,
      Math.max(40, Math.min(190, blank(a) - 20)),
    );
    return a < 0 || widest(lines) > blank(a) - 20
      ? []
      : [
          {
            lines,
            x: blank(a) - 12,
            // Level with the middle of the step, or from its top down where it is the taller.
            y:
              lines.length * LINE <= (b - a) * ROW
                ? (rowY(a) + rowY(b)) / 2 + 4 - ((lines.length - 1) * LINE) / 2
                : rowY(a) + 10,
            rule: { x: blank(a) - 5.5, y0: rowY(a), y1: rowY(b) },
          },
        ];
  });

  /** The official count beside the strip's column of the same 31 March, in the words the strip has room for. */
  const official = $derived.by(() => {
    const i = grid.official.quarter - first;
    const count = formatCount(grid.official.registrants);
    // The text lies along the top of the strip, to the first column that stands tall enough to meet it.
    const until = grid.columns.findIndex((c, at) => at > i && ys(c.total) < 18);
    const room = xAt(until < 0 ? n : until) - xAt(i) - 4;
    const text = [
      `The official register had ${count} firms in March ${String(quarterYear(grid.official.quarter))}; ${formatCount(grid.official.here)} are here`,
      `official register, March ${String(quarterYear(grid.official.quarter))}: ${count}`,
      `official register: ${count}`,
    ].find((t) => textWidth(t) <= room);
    return { i, y: ys(grid.official.registrants), text };
  });

  /** The first, the highest and the last column of the strip say how many firms they are. */
  const totals = $derived.by(() => {
    const [peak, last] = [grid.columns.indexOf(grid.peak), n - 1];
    const half = (i: number): number => textWidth(formatCount(grid.columns[i]?.total ?? 0)) / 2;
    const crowded = peak !== last && centre(last) - centre(peak) < half(peak) + half(last) + 6;
    return [
      { i: 0, x: centre(0), anchor: "middle" },
      ...(peak === 0 || peak === last
        ? []
        : [
            crowded
              ? { i: peak, x: xAt(peak + 1), anchor: "end" }
              : { i: peak, x: centre(peak), anchor: "middle" },
          ]),
      crowded
        ? { i: last, x: xAt(last) - 1, anchor: "start" }
        : { i: last, x: centre(last), anchor: "middle" },
    ];
  });

  /** The cell under the pointer or chosen by the keyboard, or a column of the strip. */
  let active = $state<{ readonly row: number; readonly col: number }>();
  let bar = $state<number>();
  const column = $derived(bar ?? active?.col);
  const cell = $derived.by(() => {
    const firm = rows[active?.row ?? -1];
    const at = grid.columns[active?.col ?? -1];
    if (active === undefined || firm === undefined || at === undefined) return undefined;
    const filed = firm.cells.get(at.quarter);
    const says =
      filed !== undefined
        ? filed.state === "clients"
          ? `names ${plural(filed.clients, "client")}${filed.lists > 1 ? ` on the longer of ${String(filed.lists)} lists` : ""}`
          : filed.state === "nil"
            ? "nil return"
            : "blank return"
        : at.missing
          ? "no return: not published for any firm"
          : at.quarter < firm.first
            ? "no return: before its first"
            : at.quarter > firm.last
              ? "no return: after its last"
              : "no return";
    // What the colour of the cell cannot say: a first return is for the months before the firm
    // joined and is mostly nil, and three cells of 2015 Q4 have a second list that is not counted.
    const notes = [
      ...(at.quarter !== firm.first
        ? []
        : firm.first === firm.registeredQuarter - 1
          ? ["Its first return, for the quarter before it registered"]
          : firm.first === firm.registeredQuarter
            ? ["Its first return, for the quarter it registered in"]
            : ["Its first return on the profile"]),
      ...(filed !== undefined && filed.leftOut > 0
        ? ["A second list for the quarter looks misdated and is left out"]
        : []),
    ];
    const lines = notes.reduce((sum, note) => sum + Math.ceil(textWidth(note) / 240), 0);
    return { firm, at, filed, says, notes, ...active, y: rowY(active.row), tip: TIP + lines * 8 };
  });

  let box = $state<HTMLElement>();
  /** What was chosen before a touch began, to give back if the touch turns out to be a scroll. */
  let held: readonly [typeof active, typeof bar] = [undefined, undefined];
  const clear = () => ([active, bar] = [undefined, undefined]);

  /**
   * The cell or the column of the strip at the pointer. A finger keeps what it chose after it lifts,
   * and a drag that began sideways moves the choice with it, kept to the nearest column, as a 2 px
   * row is found by sliding and not by a tap.
   */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left - PAD.left, e.clientY - bounds.top - PAD.top];
    const at = Math.floor((x * n) / plot);
    const col = e.pointerType === "mouse" ? at : Math.max(0, Math.min(n - 1, at));
    const row = Math.floor((y - top) / ROW);
    const inside = col >= 0 && col < n;
    bar = inside && y >= -4 && y < STRIP + 4 ? col : undefined;
    active = inside && row >= 0 && row < rows.length ? { row, col } : undefined;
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
      row: Math.max(0, Math.min(rows.length - 1, (active?.row ?? 0) + (active ? step[0] : 0))),
      col: Math.max(0, Math.min(n - 1, (active?.col ?? n - 1) + (active ? step[1] : 0))),
    };
  }
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<div class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs">
  <Key
    label="What the return says"
    items={STACK.map((o) => ({ label: OUTCOMES[o].label, colour: OUTCOMES[o].colour }))}
  />
  <span class="inline-flex items-center gap-1.5">
    <span class="inline-block size-2.5 shrink-0 rounded-[2px] border border-axis"></span>No return
  </span>
  <span class="inline-flex items-center gap-1.5">
    <span class="inline-block h-0.5 w-2 shrink-0" style:background-color={ink.primary}></span>Firm
    marked as ceased
  </span>
</div>

<div
  class="font-chart relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:this={box}
  bind:clientWidth={width}
  role="grid"
  aria-roledescription="heatmap"
  aria-label="What each firm's return says for each quarter, {formatQuarter(
    first,
  )} to {formatQuarter(
    first + n - 1,
  )}: {rows.length} rows of firms, under the number of firms filing in each quarter. Arrow keys move between cells; the table views have every firm and every quarter."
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
      padding={PAD}
    >
      <Svg>
        <defs>
          <!-- Not published: a hatch, which does not lean on how far a tint stands off the figure. -->
          <pattern
            id={hatch}
            width="4"
            height="4"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <rect width="4" height="4" fill={ink.track} />
            <rect width="1.5" height="4" fill={ink.axis} />
          </pattern>
        </defs>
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

        <!-- The strip: firms with a return for each quarter, stacked by what it says. -->
        <text x={-PAD.left} y="-9" class="axis-title">Firms filing</text>
        <line x1="0" x2={plot} y1={STRIP + 0.5} y2={STRIP + 0.5} stroke={ink.axis} />
        {#each grid.columns as c, i (c.quarter)}
          {#if c.missing}
            <rect x={xAt(i)} y="0" width={wide(i)} height={STRIP} fill="url(#{hatch})" />
          {:else}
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
          {/if}
        {/each}
        {#each totals as t (t.i)}
          {@const total = grid.columns[t.i]?.total ?? 0}
          <text
            x={t.x}
            y={ys(total) - 4}
            text-anchor={t.anchor}
            class="mark-label tabular-nums"
            fill={ink.primary}>{formatCount(total)}</text
          >
        {/each}
        {#if official.text !== undefined}
          <!-- The Registrar's own count for the same day, over the column of the firms that are here. -->
          <path
            d="M{xAt(official.i) - 1.5},{official.y}h{wide(official.i) + 3}M{centre(
              official.i,
            )},{official.y}V15"
            fill="none"
            stroke={ink.primary}
            stroke-width="1.5"
          />
          <text x={xAt(official.i) - 2} y="11" class="mark-label" fill={ink.primary}
            >{official.text}</text
          >
        {/if}

        <!-- Over the grid: its title, the quarter on no profile and the columns where rows end. -->
        <text x={-PAD.left} y={lineY(band.titleLine)} class="axis-title">{TITLE[order]}</text>
        {#each band.unpublished as u (u.i)}
          <path
            d="M{xAt(u.i) + 0.5},{top - 3}v-4H{xAt(u.i) + wide(u.i) - 0.5}v4"
            fill="none"
            stroke={ink.primary}
          />
          {#each u.lines as text, l (l)}
            <text
              x={xAt(u.i + 1)}
              y={lineY(u.line + u.lines.length - 1 - l)}
              text-anchor="end"
              class="mark-label"
              fill={ink.primary}>{text}</text
            >
          {/each}
        {/each}
        <path
          d="M{xAt(grid.earliestEnd - first) + 0.5},{top - 3}v-4H{plot - gap - 0.5}V{top -
            3}M{plot - gap - 0.5},{top - 7}V{lineY(band.endsLine) + 4}"
          fill="none"
          stroke={ink.primary}
        />
        {#each band.ends as text, l (l)}
          <text
            x={plot - gap - (band.endsLine > 0 ? 5 : 0)}
            y={lineY(band.endsLine + band.ends.length - 1 - l)}
            text-anchor="end"
            class="mark-label"
            fill={ink.primary}>{text}</text
          >
        {/each}

        <!-- The grid. -->
        {#each cells as c (c.key)}
          <path d={c.d} fill={c.fill} shape-rendering="crispEdges" />
        {/each}
        {#each marks as mark (mark.r)}
          <line
            x1={-PAD.left + 4}
            x2="-3"
            y1={rowY(mark.r) + 0.5}
            y2={rowY(mark.r) + 0.5}
            stroke={ink.axis}
          />
          <text x="-6" y={rowY(mark.r) + 13} text-anchor="end" class="tick">{mark.text}</text>
        {/each}
        {#each rows as firm, r (firm.id)}
          {#if firm.status === "ceased"}
            <rect x={plot + 3} y={rowY(r)} width="5" height={ROW} fill={ink.primary} />
          {/if}
        {/each}
        {#each asides as aside (aside.y)}
          {#if aside.rule !== undefined}
            <path
              d="M{aside.rule.x + 3},{aside.rule.y0 + 0.5}h-3V{aside.rule.y1 - 0.5}h3"
              fill="none"
              stroke={ink.primary}
            />
          {/if}
          {#each aside.lines as text, l (l)}
            <text
              x={aside.x}
              y={aside.y + l * LINE}
              text-anchor="end"
              class="mark-label"
              fill={ink.primary}>{text}</text
            >
          {/each}
        {/each}

        {#if cell !== undefined}
          <!-- The firm's row again, taller, with the pointed-at quarter framed. -->
          {@const y = cell.y - LOUPE / 2}
          <g pointer-events="none">
            <rect x="-1" y={y - 1} width={plot + 1} height={ROW + LOUPE + 2} fill={ink.surface} />
            {#each cell.firm.cells as [quarter, filed] (quarter)}
              <rect
                x={xAt(quarter - first)}
                {y}
                width={wide(quarter - first)}
                height={ROW + LOUPE}
                fill={OUTCOMES[filed.state].colour}
              />
            {/each}
            <rect
              x="-0.5"
              y={y - 1.5}
              width={plot - gap + 1}
              height={ROW + LOUPE + 3}
              fill="none"
              stroke={ink.primary}
            />
            <rect
              x={xAt(cell.col) - 1}
              y={y - 3}
              width={wide(cell.col) + 2}
              height={ROW + LOUPE + 6}
              fill="none"
              stroke={ink.primary}
              stroke-width="2"
            />
          </g>
        {:else if bar !== undefined}
          <rect
            x={xAt(bar) - 0.5}
            y="-0.5"
            width={wide(bar) + 1}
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
      {cell.firm.name}, {formatQuarter(cell.at.quarter)}: {cell.says}{#each cell.notes as note (note)}.
        {note}{/each}
    {/if}
  </p>
  {#if cell !== undefined}
    <Tip
      x={PAD.left + centre(cell.col)}
      y={PAD.top + cell.y + (cell.y > (top + bottom) / 2 ? -cell.tip : cell.tip)}
      gap={wide(cell.col) / 2 + 10}
      {width}
      {height}
    >
      <p class="text-[13px] font-semibold">{cell.firm.name}</p>
      <p class="text-secondary">
        {cell.firm.ceased === undefined
          ? STATUSES[cell.firm.status]
          : `Marked as ceased, ${formatDay(cell.firm.ceased)}`}
      </p>
      <p class="mt-1">
        {#if cell.filed !== undefined}
          <span
            class="mr-1 inline-block size-2.5 rounded-[2px]"
            style:background-color={OUTCOMES[cell.filed.state].colour}
          ></span>
        {/if}<span class="font-semibold">{formatQuarter(cell.at.quarter)}</span>
        {cell.says}
      </p>
      {#each cell.notes as note (note)}
        <p class="max-w-64 whitespace-normal text-secondary">{note}</p>
      {/each}
      <table class="mt-1 w-full tabular-nums">
        <tbody>
          <tr>
            <td class="pr-3 text-secondary">Registered</td>
            <td class="text-right">{formatDay(cell.firm.registered)}</td>
          </tr>
          <tr>
            <td class="pr-3 text-secondary">First and last return</td>
            <td class="text-right"
              >{formatQuarter(cell.firm.first)} to {formatQuarter(cell.firm.last)}</td
            >
          </tr>
          <tr>
            <td class="pr-3 text-secondary">Quarters with a return</td>
            <td class="text-right">{formatCount(cell.firm.filed)}</td>
          </tr>
          <tr>
            <td class="pr-3 text-secondary">Nil returns</td>
            <td class="text-right"
              >{formatCount(cell.firm.nil)} ({formatShare(cell.firm.nil, cell.firm.filed)})</td
            >
          </tr>
        </tbody>
      </table>
    </Tip>
  {:else if bar !== undefined}
    {@const c = grid.columns[bar]}
    {@const registrants = grid.officials.get(c?.quarter ?? -1)}
    {#if c !== undefined}
      <Tip
        x={PAD.left + centre(bar)}
        y={PAD.top + STRIP / 2}
        gap={wide(bar) / 2 + 10}
        {width}
        {height}
      >
        <p class="text-[13px] font-semibold">
          {formatQuarter(c.quarter)}
          <span class="font-normal text-secondary">{formatQuarterMonths(c.quarter)}</span>
        </p>
        {#if c.missing}
          <p class="max-w-52 whitespace-normal text-secondary">
            Not published: no profile shows this quarter, though returns were due.
          </p>
        {:else}
          <table class="mt-1 w-full tabular-nums">
            <tbody>
              <tr class="font-semibold">
                <td class="pr-3">Firms filing</td>
                <td class="pr-2 text-right">{formatCount(c.total)}</td>
                <td></td>
              </tr>
              {#each STACK.filter((o) => c.counts[o] > 0) as outcome (outcome)}
                <tr>
                  <td class="pr-3">
                    <span
                      class="mr-1 inline-block size-2.5 rounded-[2px]"
                      style:background-color={OUTCOMES[outcome].colour}
                    ></span>{OUTCOMES[outcome].label}
                  </td>
                  <td class="pr-2 text-right">{formatCount(c.counts[outcome])}</td>
                  <td class="text-right text-secondary"
                    >{formatShare(c.counts[outcome], c.total)}</td
                  >
                </tr>
              {/each}
              {#if c.first > 0}
                <tr class="text-secondary">
                  <td class="pt-1 pr-3">A firm's first return</td>
                  <td class="pt-1 pr-2 text-right">{formatCount(c.first)}</td>
                  <td></td>
                </tr>
              {/if}
            </tbody>
          </table>
          {#if c.quarter === FIRST_QUARTER}
            <p class="mt-1 max-w-56 whitespace-normal text-secondary">
              Not a full quarter of the register: the duty to register began on 1 April 2015, and a
              first return is for the three months before.
            </p>
          {/if}
          {#if registrants !== undefined}
            <p class="mt-1 max-w-56 whitespace-normal text-secondary">
              The official register had {formatCount(registrants)} firms at 31 March {quarterYear(
                c.quarter,
              )}.
            </p>
          {/if}
        {/if}
      </Tip>
    {/if}
  {/if}
</div>
