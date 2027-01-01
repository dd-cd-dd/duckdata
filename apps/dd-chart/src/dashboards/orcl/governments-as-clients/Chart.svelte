<script lang="ts">
  // A row a government, a dot for each quarter a firm's return names it and a line joining each
  // firm's quarters, under three subheads: position says which kind of government a row is, so every
  // dot is the one colour. The chart finds the dot under the pointer itself, as a dot is a point in
  // a row and not a column of the plot.
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import {
    COLOUR,
    FIRST_QUARTER,
    MISSING_QUARTER,
    MISSING_QUARTER_LABEL,
    groupBy,
    quarterYear,
  } from "../data";
  import { formatQuarter, formatQuarters, plural, textWidth } from "../format";
  import Annotation from "../Annotation.svelte";
  import MissingQuarter from "../MissingQuarter.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import type { Declared, Government, Governments } from "./load";

  let { governments }: { governments: Governments } = $props();

  const uid = $props.id();
  /** A subhead's band, the air above one that follows a group, and the room under the rows for the years. */
  const HEAD = 17;
  const APART = 3;
  const BOTTOM = 18;
  /** Under this width the names stand above their rows and the firms' names go to the tooltip. */
  const STACKED_UNDER = 640;
  /** A line is dashed across this many quarters or more without a name: the deck's "a year or more". */
  const LONG = 4;
  /** Between a firm's name and whatever stands beside it. */
  const GAP = 6;
  /** As wide as the tooltip grows (`Tip`'s `max-w-80`): the room it may need beside a dot. */
  const TIP_WIDEST = 320;

  let box = $state<HTMLDivElement>();
  let width = $state(0);

  const summary = (g: Government): string => plural(g.quarters, "quarter");
  const widest = (texts: readonly string[]): number => Math.ceil(Math.max(...texts.map(textWidth)));
  const last = $derived(governments.lastQuarter);
  const stacked = $derived(width < STACKED_UNDER);
  const left = $derived(stacked ? 3 : widest(governments.rows.map((g) => g.name)) + 12);
  // The counts are set in tabular figures, a little wider than measured.
  const right = $derived(stacked ? 3 : widest(governments.rows.map(summary)) + 16);
  const plot = $derived(Math.max(0, width - left - right));
  const slot = $derived(plot / (last + 1 - FIRST_QUARTER));
  /** Where a quarter begins, and the middle of its slot. */
  const xs = (quarter: number): number => (quarter - FIRST_QUARTER) * slot;
  const cx = (quarter: number): number => xs(quarter + 0.5);
  const r = $derived(Math.max(2.2, Math.min(stacked ? 3 : 3.75, slot * 0.4)));
  /** How far apart two firms' lines for one government run where their spans overlap. */
  const lane = $derived(Math.max(6, 2 * r + 0.5));

  interface Placed {
    readonly g: Government;
    readonly top: number;
    readonly height: number;
    /** The middle of the row's lanes. */
    readonly line: number;
    /** The baseline of what is written above them: the firms' names or, stacked, the government's. */
    readonly text: number;
  }
  /** A row is as high as its lanes need. */
  const layout = $derived.by(() => {
    const pitch = stacked ? 25 : 23;
    const heads: { readonly text: string; readonly top: number }[] = [];
    const rows: Placed[] = [];
    let top = 0;
    for (const [group, its] of groupBy(governments.rows, (g) => g.group)) {
      if (top > 0) top += APART;
      heads.push({ text: `${group} (${String(its.length)})`, top });
      top += HEAD;
      for (const g of its) {
        const extra = (g.lanes - 1) * lane;
        const first = top + pitch - (stacked ? 4.5 : 7);
        const text = first - r - (stacked ? 3.5 : 3);
        rows.push({ g, top, height: pitch + extra, line: first + extra / 2, text });
        top += pitch + extra;
      }
    }
    return { heads, rows, tall: top };
  });
  const { heads, rows, tall } = $derived(layout);
  const height = $derived(tall + BOTTOM);
  const laneY = ({ g, line }: Placed, of: number): number => line + (of - (g.lanes - 1) / 2) * lane;

  interface Dot extends Declared {
    readonly row: Placed;
    readonly cx: number;
    readonly cy: number;
  }
  const dots = $derived(
    rows.flatMap((row) =>
      row.g.declared.map((d): Dot => ({
        ...d,
        row,
        cx: cx(d.quarter),
        cy: laneY(row, d.span.lane),
      })),
    ),
  );
  /** A firm's line, a piece from each of its quarters to its next: dashed where that is far off. */
  const lines = $derived(
    rows.flatMap((row) =>
      row.g.spans.flatMap(({ on, lane }) =>
        on.slice(1).map((to, i) => {
          const from = on[i] ?? to;
          const missing = from < MISSING_QUARTER && MISSING_QUARTER < to ? 1 : 0;
          return {
            x1: cx(from),
            x2: cx(to),
            y: laneY(row, lane),
            long: to - from - 1 - missing >= LONG,
          };
        }),
      ),
    ),
  );
  /**
   * Each firm's short name above its line, at the line's start or else ending at its end. One that
   * would stand over an earlier name or another firm's dots is left to the tooltip.
   */
  const firms = $derived(
    stacked
      ? []
      : rows.flatMap(({ g, text: y }) => {
          const names: { x0: number; x1: number; y: number; text: string }[] = [];
          for (const span of g.spans) {
            const [start, end, w] = [cx(span.first) - r, cx(span.last) + r, textWidth(span.short)];
            const taken = [
              ...names,
              ...g.spans
                .filter((o) => o !== span && o.lane <= span.lane)
                .map((o) => ({ x0: cx(o.first) - r, x1: cx(o.last) + r })),
            ];
            const x0 = [start, end - w].find(
              (x) =>
                x >= -2 &&
                x + w <= plot + 2 &&
                taken.every((t) => x + w + GAP <= t.x0 || x >= t.x1 + GAP),
            );
            if (x0 !== undefined) names.push({ x0, x1: x0 + w, y, text: span.short });
          }
          return names;
        }),
  );

  const years = $derived(
    Array.from({ length: quarterYear(last) - quarterYear(FIRST_QUARTER) + 1 }, (_, i) => {
      const starts = FIRST_QUARTER + i * 4;
      return { starts, middle: (starts + Math.min(last + 1, starts + 4)) / 2 };
    }),
  );
  /** Every how many years one is named, so that the names fit side by side. */
  const every = $derived(Math.max(1, Math.ceil((textWidth("2000") + 8) / Math.max(1, slot * 4))));

  /**
   * The one annotation: the government on a return in every quarter from its first to the last, for
   * a year or longer, where the phrase fits to the left, clear of the hatched quarter.
   */
  const run = $derived.by(() => {
    const row = rows.find(({ g }) => {
      const missing = g.first < MISSING_QUARTER ? 1 : 0;
      return g.quarters >= 4 && g.quarters === last + 1 - g.first - missing;
    });
    if (row === undefined || stacked) return undefined;
    const text = `On a return every quarter since ${formatQuarter(row.g.first)}`;
    const to = { x: cx(row.g.first) - r - 1, y: row.line };
    const x = row.g.first > MISSING_QUARTER ? xs(MISSING_QUARTER) - GAP : to.x - 14;
    return x < textWidth(text) ? undefined : { text, x, y: row.line + 4, to };
  });

  /** The place in `dots` of the one the pointer or the arrow keys chose. */
  let active = $state.raw<number>();
  const clear = () => (active = undefined);
  const dot = $derived(active === undefined ? undefined : dots[active]);

  /** Chooses the dot of `row` nearest a point of the plot. */
  function choose(row: Placed, x: number, y: number) {
    const far = (d: Dot): number => Math.hypot(d.cx - x, d.cy - y);
    const nearest = dots.filter((d) => d.row === row).reduce((a, b) => (far(b) < far(a) ? b : a));
    active = dots.indexOf(nearest);
  }
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const y = e.clientY - bounds.top;
    const row = rows.find(({ top, height }) => y >= top && y < top + height);
    if (row === undefined) clear();
    else choose(row, e.clientX - bounds.left - left, y);
  }
  /** A tap anywhere else puts the tooltip away, as leaving does for a mouse. */
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) clear();
  }
  /** Left and right step through the dots in reading order, up and down go to the next row's nearest. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      clear();
      e.preventDefault();
      return;
    }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    if (active === undefined || dot === undefined) {
      active = 0;
    } else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      active = Math.max(0, Math.min(dots.length - 1, active + step));
    } else {
      const row = rows[rows.indexOf(dot.row) + step];
      if (row !== undefined) choose(row, dot.cx, row.line);
    }
  }

  /**
   * The box the tooltip places itself in. The whole chart where its widest fits beside the dot; on
   * a narrower chart it would lie over the dot it describes, so there it is given the rows under
   * the dot's row or, for a row of the lower half, those above it.
   */
  const tipBox = $derived.by(() => {
    if (dot === undefined) return undefined;
    const [x, gap] = [left + dot.cx, r + 9];
    if (x + gap + TIP_WIDEST <= width || x - gap - TIP_WIDEST >= 0)
      return { top: 0, height, x, y: dot.cy, gap };
    const [above, below] = [dot.row.top - 2, dot.row.top + dot.row.height + 2];
    return dot.row.line <= tall / 2
      ? { top: below, height: height - below, x, y: 0, gap }
      : { top: 0, height: above, x, y: above, gap };
  });
  const tip = ({ span, typed, doubt }: Dot): readonly TipRow[] => [
    { label: `Named by ${span.short}`, value: plural(span.on.length, "quarter") },
    ...(span.on.length > 1
      ? [{ label: "First to last", value: formatQuarters(span.first, span.last) }]
      : []),
    { label: `Typed as “${typed}”` },
    ...(doubt ? [{ label: "In doubt: this return's list reads as sponsors, not clients" }] : []),
  ];
</script>

{#snippet label(x: number, y: number, text: string, fill: string, weight?: number)}
  <text
    {x}
    {y}
    class="mark-label"
    font-weight={weight}
    {fill}
    stroke={ink.surface}
    stroke-width="3"
    stroke-linejoin="round"
    paint-order="stroke">{text}</text
  >
{/snippet}

<svelte:document onpointerdown={away} />

<div
  class="font-chart relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:this={box}
  bind:clientWidth={width}
  role="grid"
  aria-roledescription="timeline"
  aria-activedescendant={active === undefined ? undefined : `${uid}-dot-${String(active)}`}
  aria-label="{rows.length} governments named as clients on returns, a row each, with a dot for every quarter a firm names it, {formatQuarters(
    FIRST_QUARTER,
    last,
  )}; {MISSING_QUARTER_LABEL}. The arrow keys move between the dots and the rows; the table view has every declaration."
  tabindex="0"
  onpointerdown={point}
  onpointermove={point}
  onpointercancel={clear}
  onpointerleave={(e) => {
    if (e.pointerType === "mouse") clear();
  }}
  {onkeydown}
  onblur={clear}
>
  <div class="size-full" aria-hidden="true">
    {#if width > 0}
      <Chart xDomain={[FIRST_QUARTER, last + 1]} padding={{ left, right, top: 0, bottom: BOTTOM }}>
        <Svg>
          {#if dot !== undefined}
            <rect x={-left} y={dot.row.top} {width} height={dot.row.height} fill={ink.wash} />
          {/if}
          <MissingQuarter x={xs(MISSING_QUARTER)} y={HEAD} width={slot} height={tall - HEAD} />
          <Axis
            placement="bottom"
            rule
            tickMarks={false}
            ticks={years.filter((_, i) => i % every === 0).map((y) => y.middle)}
            format={(middle: number) => String(quarterYear(middle))}
            classes={{ tickLabel: "tick" }}
          />
          <!-- A tick where each year begins: the years' names stand between them. -->
          {#each years.slice(1) as { starts } (starts)}
            <line x1={xs(starts)} x2={xs(starts)} y1={tall} y2={tall + 4} stroke={ink.axis} />
          {/each}

          {#each heads as { text, top } (text)}
            {@render label(-left, top + 12, text, ink.primary, 600)}
          {/each}

          {#each rows as { g, line, text } (g.name)}
            <!-- A dotted leader from the name to its dots, which may be most of the plot away. -->
            <line x1="0" x2={plot} y1={line} y2={line} stroke={ink.axis} stroke-dasharray="1 5" />
            {#if stacked}
              {@render label(-left, text, g.name, ink.primary)}
              {@render label(
                textWidth(g.name) + 8 - left,
                text,
                `${summary(g)} · ${g.spans.length > 1 ? plural(g.spans.length, "firm") : g.spans.map((s) => s.short).join()}`,
                ink.secondary,
              )}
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

          {#each lines as l, i (i)}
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
          {#each firms as f, i (i)}
            {@render label(f.x0, f.y, f.text, ink.secondary)}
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
            <Annotation {...run} anchor="end" />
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
  {#each rows as row (row.g.name)}
    {@const g = row.g}
    <div role="row" class="sr-only">
      <span role="rowheader"
        >{g.name}, {g.group}: {summary(g)}, {formatQuarters(g.first, g.last)}</span
      >
      {#each dots as d, i (i)}
        {#if d.row === row}
          <span role="gridcell" id="{uid}-dot-{i}"
            >{g.name}, {formatQuarter(d.quarter)}: named by {d.span.firm} as {d.typed}</span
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
          <TipRows title={dot.row.g.name} sub={formatQuarter(dot.quarter)} rows={tip(dot)} />
        </Tip>
      </div>
    {/if}
  </div>
</div>
