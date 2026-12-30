<script lang="ts">
  // A coverage strip: one row a source, one column a quarter. LayerChart lays the chart out and
  // draws the year axes; the rows are plain SVG, laid out here because their heights follow the
  // words that stand in them, and the pointer is read from the chart's box.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink, palette } from "../../../palette";
  import { quarterYear } from "../data";
  import { formatQuarter, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import type { Coverage, State } from "./load";
  import { GROUPS, NOWHERE, STATE_WORDS, sources, type Mark, type Source } from "./rows";

  let { coverage }: { coverage: Coverage } = $props();
  /** Names the hatch of a fragment, apart from any other chart's on the page. */
  const hatch = $props.id();

  /** The one hue: a source holds rows. A fragment is the same hue hatched, an unreadable file grey. */
  const HELD = palette.categorical[0];
  const TINT = `color-mix(in srgb, ${HELD} 35%, ${ink.surface})`;
  const HATCH = `repeating-linear-gradient(45deg, ${HELD} 0 2px, ${TINT} 2px 5px)`;
  const GREY = ink.mixed;
  /** The rim of a dot, which parts it from one it lies on. */
  const RIM = `color-mix(in srgb, ${HELD} 60%, ${ink.primary})`;

  /** A line of words, a cell's height, a group's heading and the least room over a row when wide. */
  const LINE = 15;
  const CELL = 20;
  const HEADING = 26;
  const HEAD = 22;
  /** A character of the table names, which are set in the monospace at 10.5 px. */
  const MONO = 6.35;

  let width = $state(0);
  let box = $state<HTMLDivElement>();
  /** Wide: the rows' names stand in a gutter on the left. Narrow: each stands over its row. */
  const wide = $derived(width >= 720);
  const PAD = $derived(
    wide
      ? { left: 232, right: 16, top: 22, bottom: 46 }
      : { left: 2, right: 12, top: 22, bottom: 46 },
  );
  const plot = $derived(Math.max(0, width - PAD.left - PAD.right));

  const rows = $derived(sources(coverage));
  const first = $derived(coverage.quarters[0].quarter);
  const n = $derived(coverage.quarters.length);
  /** A place on the axis in px; a quarter's left edge on a whole pixel, so cells are crisp. */
  const xAt = (slot: number): number => (slot * plot) / n;
  const edge = (slot: number): number => Math.round(xAt(slot));
  /** The first quarter of each calendar year, as a place on the axis. */
  const years = $derived(
    Array.from({ length: n + 1 }, (_, i) => i).filter((i) => (first + i) % 4 === 0),
  );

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

  /** A mark in px; `dy` is how far a dot stands from the middle of its row, clear of its neighbours. */
  interface Spot {
    readonly mark: Mark;
    readonly x0: number;
    readonly x1: number;
    readonly cx: number;
    readonly dy: number;
    readonly r: number;
  }
  /** Lines of words: `x` is where they are anchored, `y` the baseline of the first. */
  interface Words {
    readonly lines: readonly string[];
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "middle" | "end";
  }
  interface Row {
    readonly source: Source;
    /** The baseline of the group's heading, where the row is the first of its group. */
    readonly heading: number | undefined;
    /** Narrow only: the baselines of the row's name and of its tables. */
    readonly name: { readonly label: number; readonly tables: number; readonly beside: boolean };
    /** The strip of marks: its top, its height and its middle; and how high its ruler of years is. */
    readonly top: number;
    readonly height: number;
    readonly cy: number;
    readonly ruler: number;
    readonly spots: readonly Spot[];
    readonly words: readonly Words[];
    /** Brackets over the gaps that have words over them. */
    readonly brackets: readonly string[];
  }

  /**
   * Every row's place. A row is as high as what stands in it: a line or two of words over a gap,
   * the counts over its dots (under them where two would touch), words in an empty stretch, dots
   * of nearly one day stacked.
   */
  const layout = $derived.by(() => {
    const out: Row[] = [];
    let y = 0;
    for (const [i, source] of rows.entries()) {
      const opens = source.group !== rows[i - 1]?.group;
      if (opens && i > 0) y += wide ? 12 : 10;
      const heading = opens ? y + 17 : undefined;
      if (opens) y += HEADING;

      // Narrow: the row's name over it, its tables beside the name where both fit on a line.
      const beside = textWidth(source.label) * 1.08 + 12 + source.tables.length * MONO <= plot;
      const name = { label: y + 12, tables: beside ? y + 12 : y + 26, beside };
      if (!wide) y += beside ? 18 : 32;

      // A dot stands at its day, in the middle of the row or as near it as keeps it clear of the
      // dots before it: the penalties of a day, and of days a pixel apart, stack and can be counted.
      const r0 = wide ? 4 : 3.25;
      const placed: { readonly cx: number; readonly dy: number }[] = [];
      const spots = source.marks.map((mark): Spot => {
        if (source.shape === "dot") {
          const cx = xAt(mark.from);
          const dy =
            Array.from({ length: 160 }, (_, k) => (k % 2 === 0 ? k / 2 : -(k + 1) / 2)).find((d) =>
              placed.every((p) => Math.hypot(p.cx - cx, p.dy - d) >= 2 * r0 + 1),
            ) ?? 0;
          placed.push({ cx, dy });
          return { mark, x0: cx - r0, x1: cx + r0, cx, dy, r: r0 };
        }
        const [x0, x1] = [edge(mark.from), edge(mark.to) - 1];
        return { mark, x0, x1, cx: (x0 + x1) / 2, dy: 0, r: 0 };
      });
      const ruler = Math.max(
        CELL,
        2 * Math.max(...placed.map((p) => Math.abs(p.dy)), 0) + 2 * r0 + 4,
      );

      // Words in a stretch without marks, which make the strip as high as they are.
      const inside = source.notes
        .filter((note) => note.place === "in")
        .map((note) => {
          const clear = source.shape === "dot" ? 2 * r0 + 6 : 8;
          const [x0, x1] = [
            xAt(note.from) + (note.anchor === "start" ? clear : 0),
            xAt(note.to) - (note.anchor === "end" ? clear : 0),
          ];
          return {
            lines: wrap(note.text, Math.max(72, x1 - x0)),
            x: note.anchor === "start" ? x0 : x1,
            anchor: note.anchor,
          };
        });
      const height = Math.max(ruler, ...inside.map((w) => w.lines.length * LINE + 2));

      // Words over a gap, with a bracket (a tick, over a gap too narrow for one); near the left
      // edge they start at it.
      const over = source.notes
        .filter((note) => note.place === "over")
        .map((note) => {
          const [x0, x1] = [edge(note.from), edge(note.to) - 1];
          const lines = wrap(note.text, note.anchor === "end" ? Math.max(120, x1) : plot);
          const half = widest(lines) / 2;
          return {
            lines,
            x:
              note.anchor === "end"
                ? Math.max(x1, widest(lines))
                : Math.max(half, Math.min(plot - half, (x0 + x1) / 2)),
            anchor: note.anchor,
            bracket:
              x1 - x0 >= 10
                ? `M${String(x0 + 0.5)},-3v-4H${String(x1 - 0.5)}v4`
                : `M${String((x0 + x1) / 2)},-2v-7`,
          };
        });

      // A dot's count over it; where any two of a row would come close, every other one under its
      // dot, so the row reads as one zigzag and not as a line with a stray.
      const labelled = spots
        .filter((s) => s.mark.label !== "")
        .map((s) => {
          const text = wide ? s.mark.long : s.mark.label;
          const half = textWidth(text) / 2;
          const x = Math.max(half - PAD.left, Math.min(plot + PAD.right - half - 1, s.cx));
          return { text, x, half, r: s.r };
        });
      const close = labelled.some((c, i) => {
        const before = labelled[i - 1];
        return before !== undefined && c.x - c.half < before.x + before.half + 8;
      });
      const counts = labelled.map((c, i) => ({ ...c, under: close && i % 2 === 1 }));

      // The room over the strip: what the words and the counts need; wide, a line at least, but
      // under a heading, which parts the rows by itself.
      const need = Math.max(
        0,
        ...over.map((w) => w.lines.length * LINE + 11),
        ...counts.filter((c) => !c.under).map((c) => c.r + 16 - height / 2),
      );
      const top = y + Math.ceil(wide ? Math.max(opens ? 4 : HEAD, need) : need);
      const cy = top + height / 2;
      const foot = counts.some((c) => c.under) ? 12 : 0;
      y = top + height + foot + (wide ? 0 : 10);

      out.push({
        source,
        heading,
        name,
        top,
        height,
        cy,
        ruler,
        spots,
        words: [
          ...inside.map((w): Words => ({
            lines: w.lines,
            x: w.x,
            y: cy - ((w.lines.length - 1) * LINE) / 2 + 4,
            anchor: w.anchor,
          })),
          ...over.map((w): Words => ({
            lines: w.lines,
            x: w.x,
            y: top - 13 - (w.lines.length - 1) * LINE,
            anchor: w.anchor,
          })),
          ...counts.map((c): Words => ({
            lines: [c.text],
            x: c.x,
            y: c.under ? cy + c.r + 13 : cy - c.r - 4,
            anchor: "middle",
          })),
        ],
        brackets: over.map((w) => w.bracket),
      });
    }

    // Under a rule: the band with no marks.
    const rule = y + (wide ? 14 : 4);
    const lines = wrap(NOWHERE.text, Math.max(120, plot - 16));
    const top = rule + (wide ? 8 : 26);
    const height = lines.length * LINE + 8;
    return {
      rows: out,
      nowhere: { rule, top, height, cy: top + height / 2, lines, name: rule + 19 },
      height: top + height + 8,
    };
  });
  const height = $derived(PAD.top + layout.height + PAD.bottom);

  // What the pointer or the keyboard is on: a row and one of its marks.
  let at = $state.raw<{ readonly row: number; readonly spot: number }>();
  const told = $derived.by(() => {
    const row = at === undefined ? undefined : layout.rows[at.row];
    const spot = at === undefined ? undefined : row?.spots[at.spot];
    return row === undefined || spot === undefined ? undefined : { row, spot };
  });
  const clear = () => (at = undefined);

  /**
   * The mark of row `r` at (`x`, `y`): the cell or bar that holds `x`, or the dot within reach. In
   * a row of single dots anywhere over or under a dot is on it; where dots stack, the nearest is.
   */
  function spotAt(r: number, x: number, y: number): number {
    const row = layout.rows[r];
    if (row === undefined) return -1;
    if (row.source.shape !== "dot") return row.spots.findIndex((s) => x >= s.x0 && x <= s.x1 + 1);
    const stacked = row.spots.some((s) => s.dy !== 0);
    const reach = row.spots.map((s) => Math.hypot(s.cx - x, stacked ? row.cy + s.dy - y : 0) - s.r);
    const nearest = reach.indexOf(Math.min(...reach));
    return (reach[nearest] ?? Infinity) <= 8 ? nearest : -1;
  }
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left - PAD.left, e.clientY - bounds.top - PAD.top];
    const row = layout.rows.findIndex((r) => y >= r.top - 5 && y < r.top + r.height + 5);
    const spot = spotAt(row, x, y);
    at = spot === -1 ? undefined : { row, spot };
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) clear();
  }
  /** Left and right step along a row; up and down go to the nearest mark of the next row. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && at !== undefined) {
      clear();
      e.preventDefault();
      return;
    }
    const steps: Partial<Record<string, readonly [number, number]>> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
    };
    const step = steps[e.key];
    if (step === undefined) return;
    e.preventDefault();
    if (at === undefined || told === undefined) {
      at = { row: 0, spot: 0 };
      return;
    }
    const row = Math.max(0, Math.min(layout.rows.length - 1, at.row + step[0]));
    const spots = layout.rows[row]?.spots ?? [];
    const reach = spots.map((s) => Math.abs(s.cx - told.spot.cx));
    at = {
      row,
      spot:
        row === at.row
          ? Math.max(0, Math.min(spots.length - 1, at.spot + step[1]))
          : reach.indexOf(Math.min(...reach)),
    };
  }

  const flat = $derived(layout.rows.flatMap((row) => row.spots.map((spot) => ({ row, spot }))));
  const sentence = (source: Source, mark: Mark): string =>
    [
      `${source.label}, ${mark.when}: ${STATE_WORDS[mark.state].toLowerCase()}`,
      mark.says,
      ...mark.facts.map(([label, value]) => `${label}: ${value}`),
      ...mark.list,
    ].join(". ");

  /** A state as a swatch in the key or a tooltip; no rows has none. */
  const SWATCH: Readonly<Record<Exclude<State, "none">, string>> = {
    held: `background:${HELD}`,
    fragment: `background:${HATCH}`,
    unreadable: `box-shadow:inset 0 0 0 1.5px ${GREY}`,
  };
  const SIDES = ["top", "bottom"] as const;
  const halo = "stroke-surface stroke-[3px] [paint-order:stroke]";
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

<ul
  class="font-chart flex flex-wrap items-center gap-x-4 gap-y-1 text-xs"
  aria-label="What the lake has"
>
  <li class="inline-flex items-center gap-1.5">
    <span class="inline-block size-2.5 shrink-0 rounded-[2px]" style={SWATCH.held}></span>
    <span class="inline-block size-2 shrink-0 rounded-full" style={SWATCH.held}></span>
    {STATE_WORDS.held}
  </li>
  <li class="inline-flex items-center gap-1.5">
    <span class="inline-block size-2.5 shrink-0 rounded-[2px]" style={SWATCH.fragment}></span>
    {STATE_WORDS.fragment}
  </li>
  <li class="inline-flex items-center gap-1.5">
    <span class="inline-block size-2.5 shrink-0 rounded-[2px]" style={SWATCH.unreadable}></span>
    <span class="inline-block size-2 shrink-0 rounded-full" style={SWATCH.unreadable}></span>
    {STATE_WORDS.unreadable}
  </li>
  <li>No mark: no rows</li>
  <li class="text-secondary">· a square is a quarter, a dot a file, a count or a named penalty</li>
</ul>

<div
  class="font-chart relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:this={box}
  bind:clientWidth={width}
  tabindex="0"
  role="slider"
  aria-label="What each source of the register holds, {formatQuarter(first)} to {formatQuarter(
    first + n - 1,
  )}: {rows.length} rows of sources over {n} quarters. Arrow keys move between marks; the table views have every count."
  aria-valuemin={0}
  aria-valuemax={flat.length - 1}
  aria-valuenow={Math.max(
    0,
    flat.findIndex((f) => f.spot === told?.spot),
  )}
  aria-valuetext={told === undefined ? "No mark chosen" : sentence(told.row.source, told.spot.mark)}
  onpointerdown={point}
  onpointermove={point}
  onpointerleave={(e) => {
    if (e.pointerType === "mouse") clear();
  }}
  {onkeydown}
  onblur={clear}
>
  {#if width > 0}
    <Chart
      data={[...coverage.quarters]}
      x="quarter"
      xScale={scaleLinear()}
      xDomain={[first, first + n]}
      padding={PAD}
    >
      <Svg>
        <defs>
          <pattern
            id={hatch}
            width="5"
            height="5"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <rect width="5" height="5" fill={TINT} />
            <rect width="2" height="5" fill={HELD} />
          </pattern>
        </defs>
        <!-- A year over and under the middle of its quarters; every other year where they would touch. -->
        {#each SIDES as placement (placement)}
          <Axis
            {placement}
            rule={placement === "bottom"}
            tickMarks={false}
            ticks={years
              .filter((i) => i < n && (wide || quarterYear(first + i) % 2 === 1))
              .map((i) => first + i + 2)}
            format={(q: number) => String(quarterYear(q))}
            classes={{ tickLabel: "tick" }}
          />
        {/each}
        <text x="0" y={layout.height + 38} class="axis-title">Calendar quarter</text>

        {#each layout.rows as row, r (row.source.key)}
          {@const source = row.source}
          {#if row.heading !== undefined}
            <line
              x1={-PAD.left}
              x2={plot}
              y1={row.heading - 17.5}
              y2={row.heading - 17.5}
              stroke={ink.hairline}
            />
            <text x={-PAD.left} y={row.heading} class="axis-title">{GROUPS[source.group]}</text>
          {/if}
          {#if wide}
            <text x={-PAD.left + 1} y={row.cy - 2} class="mark-label" fill={ink.primary}
              >{source.label}</text
            >
            <text
              x={-PAD.left + 1}
              y={row.cy + 11}
              class="font-mono"
              font-size="10.5"
              fill={ink.secondary}>{source.tables}</text
            >
          {:else}
            <text x="0" y={row.name.label} class="mark-label" font-weight="600" fill={ink.primary}>
              {source.label}
              {#if row.name.beside}
                <tspan
                  dx="6"
                  class="font-mono"
                  font-size="10.5"
                  font-weight="400"
                  fill={ink.secondary}>{source.tables}</tspan
                >
              {/if}
            </text>
            {#if !row.name.beside}
              <text
                x="0"
                y={row.name.tables}
                class="font-mono"
                font-size="10.5"
                fill={ink.secondary}>{source.tables}</text
              >
            {/if}
          {/if}

          <g transform="translate(0,{row.top})">
            <!-- The years, as a ruler in the row: they show between the cells of a filled one. -->
            {#each years as i (i)}
              <line
                x1={edge(i) - 0.5}
                x2={edge(i) - 0.5}
                y1={row.height / 2 - row.ruler / 2}
                y2={row.height / 2 + row.ruler / 2}
                stroke={ink.hairline}
              />
            {/each}
            {#each row.spots as s (s.mark.key)}
              {#if source.shape === "dot"}
                <circle
                  cx={s.cx}
                  cy={row.height / 2 + s.dy}
                  r={s.mark.state === "held" ? s.r : s.r - 0.75}
                  fill={s.mark.state === "held" ? HELD : ink.surface}
                  stroke={s.mark.state === "held" ? RIM : GREY}
                  stroke-width={s.mark.state === "held" ? 1 : 1.5}
                />
              {:else if s.mark.state === "unreadable"}
                <rect
                  x={s.x0 + 0.5}
                  y={row.height / 2 - CELL / 2 + 0.5}
                  width={Math.max(1, s.x1 - s.x0 - 1)}
                  height={CELL - 1}
                  fill="none"
                  stroke={GREY}
                />
              {:else if s.mark.state !== "none"}
                <rect
                  x={s.x0}
                  y={row.height / 2 - CELL / 2}
                  width={s.x1 - s.x0}
                  height={CELL}
                  fill={s.mark.state === "held" ? HELD : `url(#${hatch})`}
                />
              {/if}
            {/each}
            {#each row.brackets as d (d)}
              <path {d} fill="none" stroke={ink.primary} />
            {/each}
          </g>
          {#each row.words as w (`${String(w.x)} ${String(w.y)}`)}
            {#each w.lines as line, l (l)}
              <text
                x={w.x}
                y={w.y + l * LINE}
                text-anchor={w.anchor}
                class="mark-label pointer-events-none tabular-nums {halo}"
                fill={ink.primary}>{line}</text
              >
            {/each}
          {/each}

          {#if told?.row === row && at?.row === r}
            {@const s = told.spot}
            {#if source.shape === "dot"}
              <circle
                cx={s.cx}
                cy={row.cy + s.dy}
                r={s.r + 2.5}
                fill="none"
                stroke={ink.primary}
                stroke-width="1.5"
                pointer-events="none"
              />
            {:else}
              <rect
                x={s.x0 - 1}
                y={row.cy - CELL / 2 - 1}
                width={s.x1 - s.x0 + 2}
                height={CELL + 2}
                fill="none"
                stroke={ink.primary}
                stroke-width="2"
                pointer-events="none"
              />
            {/if}
          {/if}
        {/each}

        <!-- What no source holds, for any quarter: the same width, and no mark. -->
        <line
          x1={-PAD.left}
          x2={plot}
          y1={layout.nowhere.rule + 0.5}
          y2={layout.nowhere.rule + 0.5}
          stroke={ink.axis}
        />
        <text
          x={-PAD.left}
          y={wide ? layout.nowhere.cy + 5 : layout.nowhere.name}
          class="axis-title">{NOWHERE.label}</text
        >
        {#each years as i (i)}
          <line
            x1={edge(i) - 0.5}
            x2={edge(i) - 0.5}
            y1={layout.nowhere.top}
            y2={layout.nowhere.top + layout.nowhere.height}
            stroke={ink.hairline}
          />
        {/each}
        {#each layout.nowhere.lines as line, l (l)}
          <text
            x={plot / 2}
            y={layout.nowhere.cy - ((layout.nowhere.lines.length - 1) * LINE) / 2 + 4 + l * LINE}
            text-anchor="middle"
            class="mark-label {halo}"
            fill={ink.primary}>{line}</text
          >
        {/each}
      </Svg>
    </Chart>
  {/if}

  {#if told !== undefined}
    {@const { source } = told.row}
    {@const { mark } = told.spot}
    <Tip
      x={PAD.left + told.spot.cx}
      y={PAD.top + told.row.cy + told.spot.dy}
      gap={(told.spot.x1 - told.spot.x0) / 2 + 12}
      {width}
      {height}
    >
      <p class="text-[13px] font-semibold">{source.label}</p>
      <p class="font-mono text-[10.5px] text-secondary">{source.tables}</p>
      <p class="mt-1.5 font-semibold">{mark.when}</p>
      <p class="flex items-center gap-1.5">
        {#if mark.state !== "none"}
          <span class="inline-block size-2.5 shrink-0 rounded-[2px]" style={SWATCH[mark.state]}
          ></span>
        {/if}
        {STATE_WORDS[mark.state]}
      </p>
      <p class="mt-1 max-w-60 whitespace-normal text-secondary">{mark.says}</p>
      {#if mark.facts.length > 0}
        <table class="mt-1 w-full tabular-nums">
          <tbody>
            {#each mark.facts as [label, value] (label)}
              <tr>
                <td class="pr-3">{label}</td>
                <td class="text-right font-semibold">{value}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}
      {#each mark.list as item (item)}
        <p class="max-w-60 whitespace-normal">{item}</p>
      {/each}
    </Tip>
  {/if}
</div>
