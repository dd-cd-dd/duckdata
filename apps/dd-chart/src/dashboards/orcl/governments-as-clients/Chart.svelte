<script lang="ts">
  // A row a government, a dot for each quarter a firm's return names it and a line joining each
  // firm's quarters, under three subheads: position says which kind of government a row is, so every
  // dot is the one colour. LayerChart lays the chart out and draws the axis; the marks and labels
  // are plain SVG on a scale of the chart's own size, and the chart finds the dot under the pointer
  // itself, as a dot is a point in a row and not a column of the plot.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import {
    COLOUR,
    FIRST_QUARTER,
    MISSING_QUARTER,
    MISSING_QUARTER_LABEL,
    quarterYear,
  } from "../data";
  import { formatQuarter, formatQuarters, plural, textWidth } from "../format";
  import Annotation from "../Annotation.svelte";
  import MissingQuarter from "../MissingQuarter.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { GROUPS, type Declared, type Government, type Governments } from "./load";

  let { governments }: { governments: Governments } = $props();

  /** Names the spoken rows and cells apart from any other chart's on the page. */
  const uid = $props.id();
  /** A subhead's band, the air above one that follows a group, and the room under the rows for the years. */
  const HEAD = 17;
  const APART = 3;
  const BOTTOM = 18;
  /** A row, with the names beside the rows and, stacked, with each name above its own. */
  const PITCH = { beside: 23, stacked: 21 } as const;
  /** Under this width the names stand above their rows and the firms' names go to the tooltip. */
  const STACKED_UNDER = 640;
  /**
   * A line is dashed across this many quarters or more that the firm's returns do not name it: "a
   * year or more unnamed" in the section's deck.
   */
  const LONG = 4;
  /** Between a firm's name and whatever stands beside it. */
  const GAP = 6;
  /** As wide as the tooltip grows (`Tip`'s `max-w-80`): the room it may need beside a dot. */
  const TIP_WIDEST = 320;

  let box = $state<HTMLDivElement>();
  let width = $state(0);

  const rowsOf = $derived(governments.rows);
  const summary = (g: Government): string => plural(g.quarters, "quarter");
  /** After the count where the names stand above their rows: the one firm, or how many there are. */
  const through = (g: Government): string =>
    (g.spans.length === 1 ? g.spans[0]?.short : undefined) ?? plural(g.spans.length, "firm");
  const widest = (texts: readonly string[]): number =>
    Math.ceil(Math.max(0, ...texts.map(textWidth)));
  const last = $derived(governments.lastQuarter);
  const xDomain = $derived<[number, number]>([FIRST_QUARTER, last + 1]);
  const stacked = $derived(width < STACKED_UNDER);

  /**
   * Where everything stands at this width. A row is as high as its lanes need; `line` is the middle
   * of them and `text` the baseline of what is written above it: the firms' names or, stacked, the
   * government's.
   */
  const layout = $derived.by(() => {
    const left = stacked ? 3 : widest(rowsOf.map((g) => g.name)) + 12;
    // The counts are set in tabular figures, a little wider than measured.
    const right = stacked ? 3 : widest(rowsOf.map(summary)) + 16;
    const plot = Math.max(0, width - left - right);
    const slot = plot / (last - FIRST_QUARTER + 1);
    // Stacked, a name stands close under the dots of the row above: smaller dots keep clear of it.
    const r = Math.max(2.2, Math.min(stacked ? 3 : 3.75, slot * 0.4));
    /** How far apart two firms' lines for one government run where their spans overlap. */
    const lane = Math.max(6, 2 * r + 0.5);
    const pitch = stacked ? PITCH.stacked : PITCH.beside;
    const heads: { readonly text: string; readonly top: number }[] = [];
    const rows: {
      readonly g: Government;
      readonly top: number;
      readonly height: number;
      readonly line: number;
      readonly text: number;
    }[] = [];
    let top = 0;
    for (const [at, g] of rowsOf.entries()) {
      if (g.group !== rowsOf[at - 1]?.group) {
        if (at > 0) top += APART;
        heads.push({ text: `${GROUPS[g.group]} (${String(governments.groups[g.group])})`, top });
        top += HEAD;
      }
      const extra = (g.lanes - 1) * lane;
      const first = top + pitch - (stacked ? 4.5 : 7);
      rows.push({
        g,
        top,
        height: pitch + extra,
        line: first + extra / 2,
        text: first - r - (stacked ? 3.5 : 3),
      });
      top += pitch + extra;
    }
    return { left, right, plot, slot, r, lane, heads, rows, tall: top };
  });
  const { left, right, plot, slot, r, lane, heads, rows, tall } = $derived(layout);
  const xs = $derived(scaleLinear().domain(xDomain).range([0, plot]));
  /** The middle of a quarter's slot. */
  const cx = (quarter: number): number => xs(quarter + 0.5);
  const laneY = (row: number, of: number): number => {
    const at = rows[row];
    return at === undefined ? 0 : at.line + (of - (at.g.lanes - 1) / 2) * lane;
  };
  const height = $derived(tall + BOTTOM);

  /**
   * Each firm's short name above its line: at the line's start, or past another name or another
   * firm's line in the way there, or ending where its line ends. A name never stands over another
   * firm's dots, whenever those are, or it would name the wrong firm: only over its own, and over a
   * line in a lane below where that runs under its own. Of every way to place a row's names, the
   * one that shows the most is taken, and a name with no room is left to the pointer: `undefined`
   * here.
   */
  interface Held {
    readonly x0: number;
    readonly x1: number;
  }
  const hatch = $derived<Held>({ x0: xs(MISSING_QUARTER), x1: xs(MISSING_QUARTER + 1) });
  const placed = $derived(
    rows.map(({ g }) => {
      const place = (i: number, before: readonly Held[]): readonly (number | undefined)[] => {
        const span = g.spans[i];
        if (span === undefined) return [];
        const w = textWidth(span.short);
        const [start, end] = [cx(span.first) - r, cx(span.last) + r];
        const blocked: readonly Held[] = [
          ...before,
          ...g.spans
            .filter((o) => o !== span)
            .flatMap((o): Held[] => {
              const [x0, x1] = [cx(o.first) - r, cx(o.last) + r];
              // A line in a lane below is another firm's alone only beyond this one's own.
              return o.lane <= span.lane
                ? [{ x0, x1 }]
                : [
                    { x0, x1: Math.min(x1, start) - GAP },
                    { x0: Math.max(x0, end) + GAP, x1 },
                  ].filter((held) => held.x0 < held.x1);
            }),
        ];
        const fits = [
          start,
          ...[...blocked, hatch]
            .map((b) => b.x1 + GAP)
            .filter((x) => x > start && x < end - 2 * r)
            .toSorted((a, b) => a - b),
          end - w,
        ].filter(
          (x) =>
            x >= -2 &&
            x + w <= plot + 2 &&
            blocked.every((b) => x + w + GAP <= b.x0 || x >= b.x1 + GAP),
        );
        // Clear of the hatched quarter first; over it only if nowhere else.
        const over = (x: number): boolean => x + w > hatch.x0 + 3 && x < hatch.x1 - 3;
        const free = [...fits.filter((x) => !over(x)), ...fits.filter(over)];
        const shown = (xs: readonly (number | undefined)[]): number =>
          xs.filter((x) => x !== undefined).length;
        let best: readonly (number | undefined)[] = [undefined, ...place(i + 1, before)];
        for (const x of free) {
          const tried = [x, ...place(i + 1, [...before, { x0: x, x1: x + w }])];
          if (shown(tried) > shown(best)) best = tried;
        }
        return best;
      };
      return stacked ? g.spans.map(() => undefined) : place(0, []);
    }),
  );

  /** A dot is a declaration: one firm's return for one quarter names the government. */
  interface Dot extends Declared {
    readonly cx: number;
    readonly cy: number;
  }
  const dots = $derived(
    governments.declared.map((d): Dot => ({
      ...d,
      cx: cx(d.quarter),
      cy: laneY(d.row, rowsOf[d.row]?.spans[d.span]?.lane ?? 0),
    })),
  );
  /** A firm's line, a piece from each of its quarters to its next: dashed where that is far off. */
  const lines = $derived(
    rowsOf.flatMap((g, row) =>
      g.spans.flatMap((span) =>
        span.on.slice(1).map((to, i) => {
          const from = span.on[i] ?? to;
          return {
            key: `${g.name}|${span.id}|${String(to)}`,
            x1: cx(from),
            x2: cx(to),
            y: laneY(row, span.lane),
            long: to - from - 1 - (from < MISSING_QUARTER && MISSING_QUARTER < to ? 1 : 0) >= LONG,
          };
        }),
      ),
    ),
  );

  /** A year under the middle of its quarters: every one where the names fit side by side, else every `every`th. */
  const years = $derived.by(() => {
    const [from, to] = [quarterYear(FIRST_QUARTER), quarterYear(last)];
    const every = Math.max(1, Math.ceil((textWidth("2000") + 8) / Math.max(1, slot * 4)));
    return Array.from({ length: to - from + 1 }, (_, i) => from + i).map((year) => {
      const [a, b] = [Math.max(FIRST_QUARTER, year * 4), Math.min(last + 1, year * 4 + 4)];
      return {
        year,
        starts: year * 4,
        middle: (a + b) / 2,
        // A year cut short at an end of the axis goes unnamed where its name has no room.
        named: (year - from) % every === 0 && (b - a) * slot * every >= textWidth("2000") - 6,
      };
    });
  });

  // What the pointer, a finger or the arrow keys chose: a dot.
  let active = $state.raw<number>();
  let held = $state.raw<number>();
  const clear = () => (active = undefined);
  const dot = $derived(active === undefined ? undefined : dots[active]);
  const lit = $derived(dot === undefined ? undefined : rows[dot.row]);

  /** The firms' names as drawn: those with room, and the chosen dot's firm where it had none. */
  const firms = $derived(
    rows.flatMap(({ g, text }, row) => {
      const chosen = dot?.row === row ? dot.span : undefined;
      const hidden = chosen !== undefined && placed[row]?.[chosen] === undefined;
      return g.spans.flatMap((span, i) => {
        const x = placed[row]?.[i];
        const key = `${g.name}|${span.id}`;
        if (hidden)
          return i === chosen && !stacked
            ? [
                {
                  key,
                  x: Math.max(0, Math.min(plot - textWidth(span.short), cx(span.first) - r)),
                  y: text,
                  text: span.short,
                },
              ]
            : [];
        return x === undefined ? [] : [{ key, x, y: text, text: span.short }];
      });
    }),
  );

  /**
   * The one annotation: the government named in every quarter up to the last, where its row is
   * otherwise empty to the left of the run and the phrase fits there, clear of the hatched quarter.
   */
  const run = $derived.by(() => {
    const found = governments.run;
    const at = found === undefined ? undefined : rows[found.row];
    if (found === undefined || at === undefined || stacked) return undefined;
    if (at.g.first < found.since) return undefined;
    const text = `On a return every quarter since ${formatQuarter(found.since)}`;
    const to = { x: cx(found.since) - r - 1, y: at.line };
    const x = found.since > MISSING_QUARTER ? xs(MISSING_QUARTER) - GAP : to.x - 14;
    return x - textWidth(text) < 0 ? undefined : { text, x, y: at.line + 4, to };
  });

  /** The nearest dot within reach of the pointer. A finger reaches further than a mouse. */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left - left, e.clientY - bounds.top];
    const reach = e.pointerType === "mouse" ? Math.max(r + 5, 9) : 20;
    const nearest = dots.reduce<{ at: number | undefined; d: number }>(
      (best, d, at) => {
        const far = Math.hypot(d.cx - x, d.cy - y);
        return far < best.d ? { at, d: far } : best;
      },
      { at: undefined, d: reach },
    );
    active = nearest.at;
  }
  function onpointerdown(e: PointerEvent) {
    held = active;
    point(e);
  }
  /** A tap anywhere else puts the tooltip away, as leaving does for a mouse. */
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) clear();
  }
  /** Left and right step through the dots in reading order; up and down go to the next row's first. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      clear();
      e.preventDefault();
      return;
    }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    if (active === undefined) {
      active = 0;
    } else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      active = Math.max(0, Math.min(dots.length - 1, active + step));
    } else {
      const row = Math.max(0, Math.min(rows.length - 1, (dot?.row ?? 0) + step));
      active = dots.findIndex((d) => d.row === row);
    }
  }

  /**
   * The box the tooltip places itself in. The whole chart where its widest fits beside the dot; on
   * a narrower chart it would lie over the dot it describes, so there it is given the rows under
   * the dot's row or, for a row of the lower half, those above it.
   */
  const tipBox = $derived.by(() => {
    if (dot === undefined || lit === undefined) return undefined;
    const [x, gap] = [left + dot.cx, r + 9];
    if (x + gap + TIP_WIDEST <= width || x - gap - TIP_WIDEST >= 0)
      return { top: 0, height, x, y: dot.cy, gap };
    const [above, below] = [lit.top - 2, lit.top + lit.height + 2];
    return lit.top + lit.height / 2 <= tall / 2
      ? { top: below, height: height - below, x, y: 0, gap }
      : { top: 0, height: above, x, y: above, gap };
  });

  const tip = (d: Dot): readonly TipRow[] => {
    const span = rowsOf[d.row]?.spans[d.span];
    return [
      { label: "Firm", value: span?.short ?? "" },
      { label: "Quarter", value: formatQuarter(d.quarter) },
      { label: `Typed as “${d.typed}”` },
      { label: "Quarters named by this firm", value: String(span?.on.length ?? 0) },
      ...(d.doubt === undefined
        ? []
        : [
            {
              label: `In doubt: one of ${String(d.among)} names on this return, which reads as a list of ${d.doubt}`,
            },
          ]),
    ];
  };
</script>

<svelte:document onpointerdown={away} />

<div
  class="font-chart relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:this={box}
  bind:clientWidth={width}
  role="grid"
  aria-roledescription="timeline"
  aria-activedescendant={active === undefined ? undefined : `${uid}-dot-${String(active)}`}
  aria-label="{rowsOf.length} governments named as clients on returns, a row each in three groups, with a dot for every quarter a firm names it, {formatQuarters(
    FIRST_QUARTER,
    last,
  )}; {MISSING_QUARTER_LABEL}. The arrow keys move between the dots and the rows; the table view has every declaration."
  tabindex="0"
  {onpointerdown}
  onpointermove={point}
  onpointercancel={() => (active = held)}
  onpointerleave={(e) => {
    if (e.pointerType === "mouse") clear();
  }}
  {onkeydown}
  onblur={clear}
>
  <div class="size-full" aria-hidden="true">
    {#if width > 0}
      <Chart
        data={[...governments.declared]}
        x={(d: Declared) => d.quarter + 0.5}
        {xDomain}
        padding={{ left, right, top: 0, bottom: BOTTOM }}
      >
        <Svg>
          {#if lit !== undefined}
            <rect
              x={-left}
              y={lit.top}
              width={left + plot + right}
              height={lit.height}
              fill={ink.wash}
            />
          {/if}
          <MissingQuarter x={xs(MISSING_QUARTER)} y={HEAD} width={slot} height={tall - HEAD} />
          <Axis
            placement="bottom"
            rule
            tickMarks={false}
            ticks={years.filter((y) => y.named).map((y) => y.middle)}
            format={(middle: number) => String(quarterYear(Math.floor(middle)))}
            classes={{ tickLabel: "tick" }}
          />
          <!-- A tick where each year begins: the years' names stand between them. -->
          {#each years as y (y.year)}
            {#if y.starts > FIRST_QUARTER}
              <line x1={xs(y.starts)} x2={xs(y.starts)} y1={tall} y2={tall + 4} stroke={ink.axis} />
            {/if}
          {/each}

          {#each heads as head (head.text)}
            <text
              x={-left}
              y={head.top + 12}
              class="mark-label"
              font-weight="600"
              fill={ink.primary}
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              paint-order="stroke">{head.text}</text
            >
          {/each}

          {#each rows as { g, line, text } (g.name)}
            <!-- A dotted leader from the name to its dots, which may be most of the plot away. -->
            <line x1="0" x2={plot} y1={line} y2={line} stroke={ink.axis} stroke-dasharray="1 5" />
            {#if stacked}
              {@const long = `${summary(g)} · ${through(g)}`}
              <text
                x={-left}
                y={text}
                class="mark-label"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke"
                >{g.name}<tspan dx="8" fill={ink.secondary}
                  >{textWidth(g.name) + 8 + textWidth(long) <= left + plot
                    ? long
                    : summary(g)}</tspan
                ></text
              >
            {:else}
              <text
                x={-12}
                y={line}
                dy="0.32em"
                text-anchor="end"
                class="mark-label"
                fill={ink.primary}>{g.name}</text
              >
              <text x={plot + 12} y={line} dy="0.32em" class="tick">{summary(g)}</text>
            {/if}
          {/each}

          {#each lines as l (l.key)}
            <line
              x1={l.x1}
              x2={l.x2}
              y1={l.y}
              y2={l.y}
              stroke={ink.secondary}
              stroke-width={l.long ? 1 : 1.5}
              stroke-dasharray={l.long ? "4 3" : undefined}
            />
          {/each}
          {#each firms as f (f.key)}
            <text
              x={f.x}
              y={f.y}
              class="mark-label"
              fill={ink.secondary}
              stroke={ink.surface}
              stroke-width="3"
              stroke-linejoin="round"
              paint-order="stroke">{f.text}</text
            >
          {/each}
          {#each dots as d, i (i)}
            <circle
              cx={d.cx}
              cy={d.cy}
              {r}
              fill={COLOUR.named}
              stroke={ink.primary}
              stroke-width="0.75"
            />
          {/each}
          {#if run !== undefined}
            <Annotation x={run.x} y={run.y} text={run.text} anchor="end" to={run.to} />
          {/if}
          {#if dot !== undefined}
            <circle
              cx={dot.cx}
              cy={dot.cy}
              r={r + 3}
              fill="none"
              stroke={ink.primary}
              stroke-width="2"
            />
          {/if}
        </Svg>
      </Chart>
    {/if}
  </div>

  <!-- The same rows for a screen reader: the arrow keys move its place among the dots. -->
  {#each rows as { g }, at (g.name)}
    <div role="row" class="sr-only">
      <span role="rowheader"
        >{g.name}, {GROUPS[g.group]}: {summary(g)}, {formatQuarters(g.first, g.last)}</span
      >
      {#each dots as d, i (i)}
        {#if d.row === at}
          <span role="gridcell" id="{uid}-dot-{i}"
            >{g.name}, {formatQuarter(d.quarter)}: named by {g.spans[d.span]?.firm} as {d.typed}</span
          >
        {/if}
      {/each}
    </div>
  {/each}
  <div aria-hidden="true">
    {#if dot !== undefined && tipBox !== undefined}
      <div
        class="pointer-events-none absolute inset-x-0"
        style:top="{tipBox.top}px"
        style:height="{tipBox.height}px"
      >
        <Tip x={tipBox.x} y={tipBox.y} gap={tipBox.gap} {width} height={tipBox.height}>
          <TipRows title={rowsOf[dot.row]?.name ?? ""} rows={tip(dot)} />
        </Tip>
      </div>
    {/if}
  </div>
</div>
