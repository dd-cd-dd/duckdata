<script lang="ts">
  // A row a government, a dot for each quarter a firm's return names it, a line joining each firm's
  // quarters, and a ring for a declaration that only a quarterly file or a client's page holds.
  // LayerChart lays the chart out and draws the axis; the marks and labels are plain SVG on a scale
  // of the chart's own size, and the chart finds the dot or the row under the pointer itself, as
  // there are two kinds of thing to point at.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import { quarterYear } from "../data";
  import { formatQuarter, formatQuarterMonths, formatQuarters, plural, textWidth } from "../format";
  import Tip from "../Tip.svelte";
  import {
    KINDS,
    KIND_ORDER,
    type Clients,
    type Government,
    type Kind,
    type Mark,
    type Unreturned,
  } from "./load";
  import { formerly, peakText, rule, unreturnedText } from "./words";

  let { clients }: { clients: Clients } = $props();

  /** Names the hatch and the spoken rows and cells, apart from any other chart's on the page. */
  const uid = $props.id();
  const hatch = `${uid}-hatch`;
  /** Above the rows: the axis title and the two notes on columns, on two lines where they would meet. */
  const TOP = 44;
  const BOTTOM = 26;
  /** Under this width the names always stand above their rows, and the firms' names go to the tooltip. */
  const STACKED_UNDER = 720;
  /** How far apart two firms' lines for one government run where their spans overlap. */
  const LANE = 10;
  /** Under the lower of two such lines, for its firm's name. */
  const UNDER = 12;
  /** Between the governments on a return and those on none. */
  const APART = 10;
  /** A line is dashed across this many quarters or more that returns show and the firm's do not name. */
  const LONG = 4;
  const GAP = 6;

  let box = $state<HTMLDivElement>();
  let width = $state(0);

  /** Every row: the governments on a return, then those only a file or a client's page names. */
  const governments = $derived([...clients.governments, ...clients.offReturns]);
  /** In the right margin, or after the name where the rows are stacked: what the row adds up to. */
  const summary = (g: Government): string =>
    g.quarters === 0
      ? "on no return"
      : `${plural(g.quarters, "quarter")}${g.names.length > 1 ? `, typed ${String(g.names.length)} ways` : ""}`;
  const widest = (texts: readonly string[]): number =>
    Math.ceil(Math.max(0, ...texts.map(textWidth)));
  const xDomain = $derived<[number, number]>([clients.first, clients.last + 1]);

  /**
   * Where everything stands at this width, with the governments' names beside their rows or, stacked,
   * above them. A row is as high as its lanes need; `line` is the middle of them, `name` the baseline
   * of the name above a stacked row.
   */
  const layout = (stacked: boolean) => {
    const left = stacked ? 2 : widest(governments.map((g) => g.name)) + 12;
    const right = stacked ? 2 : widest(governments.map(summary)) + 12;
    const plot = Math.max(0, width - left - right);
    const xs = scaleLinear().domain(xDomain).range([0, plot]);
    const slot = plot / (clients.last - clients.first + 1);
    let top = 0;
    const rows = governments.map((g, i) => {
      if (i > 0 && i === clients.governments.length) top += APART;
      const extra = (g.lanes - 1) * LANE;
      const row = {
        g,
        top,
        height: (stacked ? 38 : 28) + extra + (!stacked && g.lanes > 1 ? UNDER : 0),
        line: top + (stacked ? 27 : 18) + extra / 2,
        name: top + 13,
      };
      top += row.height;
      return row;
    });
    return {
      stacked,
      left,
      right,
      plot,
      xs,
      slot,
      r: Math.max(2.2, Math.min(4.5, slot * 0.4)),
      rows,
      tall: top,
      /** The middle of a quarter's slot. */
      cx: (quarter: number): number => xs(quarter + 0.5),
      laneY: (row: number, lane: number): number => {
        const at = rows[row];
        return at === undefined ? 0 : at.line + (lane - (at.g.lanes - 1) / 2) * LANE;
      },
      columns: clients.missing.map((q) => ({ x0: xs(q), x1: xs(q + 1) })),
    };
  };
  type Layout = ReturnType<typeof layout>;
  interface Box {
    readonly x0: number;
    readonly x1: number;
  }

  /**
   * Each firm's short name by its line: above the row's first line, or, for the lower of two lines
   * that run side by side, under its own. It stands at the line's start, or past whatever is in the
   * way there (the hatched column, an earlier name, another firm's line above its own), or ending
   * where the line ends. The first choice of places in which every name of a row has room is taken;
   * if a row has none, nothing is returned, as a chart with some lines named and some not would
   * mislead.
   */
  const named = (at: Layout) => {
    const { cx, r, plot, columns } = at;
    const rows = governments.map((g, row) => {
      const under = (lane: number): boolean => lane > 0 && lane === g.lanes - 1;
      const place = (
        i: number,
        placed: readonly (Box & { readonly under: boolean })[],
      ): readonly number[] | undefined => {
        const span = g.spans[i];
        if (span === undefined) return [];
        const w = textWidth(span.short);
        const below = under(span.lane);
        const [start, end] = [cx(span.first) - r, cx(span.last) + r];
        // A name may come within 2 px of the hatch, as a dot beside it does.
        const blocked: readonly Box[] = [
          ...columns.map((c) => ({ x0: c.x0 + GAP - 2, x1: c.x1 - GAP + 2 })),
          ...placed.filter((p) => p.under === below),
          ...(below
            ? []
            : g.spans
                .filter((o) => o.lane < span.lane && o.first <= span.last && span.first <= o.last)
                .map((o) => ({ x0: cx(o.first) - r, x1: cx(o.last) + r }))),
        ];
        const free = [
          start,
          ...blocked
            .map((b) => b.x1 + GAP)
            .filter((x) => x > start && x + w <= end)
            .toSorted((a, b) => a - b),
          end - w,
        ].filter(
          (x) =>
            x >= -2 &&
            x + w <= plot + 2 &&
            blocked.every((b) => x + w + GAP <= b.x0 || x >= b.x1 + GAP),
        );
        for (const x of free) {
          const rest = place(i + 1, [...placed, { x0: x, x1: x + w, under: below }]);
          if (rest !== undefined) return [x, ...rest];
        }
        return undefined;
      };
      return place(0, [])?.map((x, i) => {
        const lane = g.spans[i]?.lane ?? 0;
        return {
          key: `${g.name}|${g.spans[i]?.id ?? ""}`,
          x,
          y: under(lane) ? at.laneY(row, lane) + r + 11.5 : at.laneY(row, 0) - r - 3.5,
          text: g.spans[i]?.short ?? "",
        };
      });
    });
    return rows.every((row) => row !== undefined) ? rows.flat() : undefined;
  };

  // Beside the rows, with every firm named, where the chart is wide enough for that; else stacked.
  const beside = $derived(layout(false));
  const firms = $derived(width < STACKED_UNDER ? undefined : named(beside));
  const { stacked, left, right, plot, xs, slot, r, rows, tall, cx, laneY, columns } = $derived(
    firms === undefined ? layout(true) : beside,
  );
  const height = $derived(TOP + tall + BOTTOM);
  /** After a stacked row's name: its firms too, where every row has room for them. */
  const through = (g: Government): string =>
    g.spans.length === 0
      ? summary(g)
      : `${plural(g.quarters, "quarter")}, named by ${g.spans.map((span) => span.short).join(", ")}`;
  const listed = $derived(
    stacked && governments.every((g) => textWidth(g.name) + 8 + textWidth(through(g)) <= plot),
  );

  /** A dot is a row of a return; a ring, a declaration that no return shows. */
  interface Spot {
    readonly row: number;
    readonly quarter: number;
    readonly cx: number;
    readonly cy: number;
    readonly kind: Kind;
  }
  type Dot =
    | (Spot & { readonly on: "return"; readonly mark: Mark })
    | (Spot & { readonly on: "elsewhere"; readonly off: Unreturned });
  const dots = $derived(
    [
      ...clients.marks.map((mark): Dot => {
        const g = governments[mark.row];
        return {
          on: "return",
          mark,
          row: mark.row,
          quarter: mark.quarter,
          cx: cx(mark.quarter),
          cy: laneY(mark.row, g?.spans[mark.span]?.lane ?? 0),
          kind: g?.kind ?? "foreign",
        };
      }),
      // On the firm's own line where it has one for the government, else in the middle of the row.
      ...clients.unreturned.map((off): Dot => {
        const g = governments[off.row];
        const lane = g?.spans.find((span) => span.id === off.id)?.lane;
        return {
          on: "elsewhere",
          off,
          row: off.row,
          quarter: off.quarter,
          cx: cx(off.quarter),
          cy: lane === undefined ? (rows[off.row]?.line ?? 0) : laneY(off.row, lane),
          kind: g?.kind ?? "foreign",
        };
      }),
    ].toSorted((a, b) => a.row - b.row || a.quarter - b.quarter),
  );
  /** A firm's line, a piece from each of its quarters to its next: dashed where that is far off. */
  const lines = $derived(
    governments.flatMap((g, row) =>
      g.spans.flatMap((span) =>
        span.on.slice(1).map((to, i) => {
          const from = span.on[i] ?? to;
          return {
            key: `${g.name}|${span.id}|${String(to)}`,
            x1: cx(from),
            x2: cx(to),
            y: laneY(row, span.lane),
            long: to - from - 1 - clients.missing.filter((q) => q > from && q < to).length >= LONG,
          };
        }),
      ),
    ),
  );

  /** A year under the middle of its quarters, every one where the names fit side by side. */
  const years = $derived.by(() => {
    const [from, to] = [quarterYear(clients.first), quarterYear(clients.last)];
    const every = Math.max(1, Math.ceil((textWidth("2000") + 8) / Math.max(1, slot * 4)));
    return Array.from({ length: to - from + 1 }, (_, i) => from + i).map((year) => {
      const [a, b] = [Math.max(clients.first, year * 4), Math.min(clients.last + 1, year * 4 + 4)];
      return {
        year,
        starts: year * 4,
        middle: (a + b) / 2,
        named: (year - from) % every === 0 && (b - a) * slot >= textWidth("2000") - 6,
      };
    });
  });

  // The two notes on columns: the quarters with the most governments, and the one no return shows.
  const UNSHOWN = "no returns shown";
  const peak = $derived(peakText(clients));
  const notes = $derived.by(() => {
    const [w, pw] = [textWidth(UNSHOWN), textWidth(peak)];
    const [from, to] = [
      Math.min(clients.last, ...clients.peak.quarters),
      Math.max(clients.first, ...clients.peak.quarters),
    ];
    const middle = (xs(from) + xs(to + 1)) / 2;
    const centred = columns.map((c) => ({
      x: Math.max(-left, Math.min(plot + right - w, (c.x0 + c.x1) / 2 - w / 2)),
      over: (c.x0 + c.x1) / 2,
    }));
    const x = Math.max(-left, Math.min(xs(from), plot + right - 2 - pw));
    // Beside the other note where there is room, else on the line above, a leader down to its
    // columns; a note the leader would cross ends just short of it.
    const raised = centred.some((u) => x < u.x + w + 10 && u.x < x + pw + 10);
    return {
      peak: { x, raised, middle },
      unshown: centred.map((u) =>
        raised && middle > u.x - 5 && middle < u.x + w + 5
          ? { ...u, x: middle > u.over ? middle - 6 - w : middle + 6 }
          : u,
      ),
    };
  });

  // What the pointer, a finger or the arrow keys chose: a dot or ring, or a whole row by its name.
  type Active =
    | { readonly kind: "mark"; readonly at: number }
    | { readonly kind: "row"; readonly at: number };
  let active = $state.raw<Active>();
  let held = $state.raw<Active>();
  const clear = () => (active = undefined);
  const dot = $derived(active?.kind === "mark" ? dots[active.at] : undefined);
  const row = $derived(active?.kind === "row" ? rows[active.at] : undefined);
  /** The row the tooltip is about: the chosen one, or the chosen dot's. */
  const lit = $derived(row ?? (dot === undefined ? undefined : rows[dot.row]));

  /**
   * The nearest dot within reach of the pointer, or else the row whose name (or summary, in the
   * right margin) it is on. A finger reaches further than a mouse, and keeps its choice once lifted.
   */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const bounds = box.getBoundingClientRect();
    const [x, y] = [e.clientX - bounds.left - left, e.clientY - bounds.top - TOP];
    const reach = e.pointerType === "mouse" ? Math.max(r + 5, 9) : 20;
    const nearest = dots.reduce<{ at: number; d: number }>(
      (best, d, at) => {
        const far = Math.hypot(d.cx - x, d.cy - y);
        return far < best.d ? { at, d: far } : best;
      },
      { at: -1, d: reach },
    );
    if (nearest.at >= 0) {
      active = { kind: "mark", at: nearest.at };
      return;
    }
    const at = rows.findIndex((row) => y >= row.top && y < row.top + row.height);
    const onName = stacked ? y < (rows[at]?.name ?? 0) + 6 : x < 0 || x > plot;
    active = at >= 0 && onName ? { kind: "row", at } : undefined;
  }
  function onpointerdown(e: PointerEvent) {
    held = active;
    point(e);
  }
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) clear();
  }
  /** Left and right step through the dots in reading order; up and down through the rows' names. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && active !== undefined) {
      clear();
      e.preventDefault();
      return;
    }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const sideways = e.key === "ArrowLeft" || e.key === "ArrowRight";
    const clamp = (at: number, length: number) => Math.max(0, Math.min(length - 1, at));
    if (sideways) {
      const from =
        active?.kind === "mark"
          ? active.at + step
          : dots.findIndex((d) => d.row === (active?.at ?? 0));
      active = { kind: "mark", at: clamp(from, dots.length) };
    } else {
      const from =
        active === undefined ? 0 : (active.kind === "row" ? active.at : (dot?.row ?? 0)) + step;
      active = { kind: "row", at: clamp(from, rows.length) };
    }
  }

  const swatch = "mr-1 inline-block size-2.5 rounded-full border border-ink align-[-1px]";
</script>

<!-- A tap anywhere else puts the tooltip away, as leaving does for a mouse. -->
<svelte:document onpointerdown={away} />

{#snippet key(fill: string, width: number)}
  <svg width="11" height="11" viewBox="-5.5 -5.5 11 11" class="shrink-0" aria-hidden="true">
    <circle r={5 - width / 2} {fill} stroke={ink.primary} stroke-width={width} />
  </svg>
{/snippet}

<div class="font-chart space-y-1 text-xs">
  <ul class="flex flex-wrap gap-x-4 gap-y-1" aria-label="Kind of government, and kind of mark">
    {#each KIND_ORDER.filter((k) => clients.kinds[k] > 0) as kind (kind)}
      <li class="inline-flex items-center gap-1.5">
        {@render key(KINDS[kind].colour, 1)}{KINDS[kind].label} ({clients.kinds[kind]})
      </li>
    {/each}
    {#if clients.unreturned.length > 0}
      <li class="inline-flex items-center gap-1.5">
        {@render key(ink.hollow, 1.5)}On no return: only a quarterly file or a client's page names
        it ({clients.unreturned.length})
      </li>
    {/if}
  </ul>
  <p class="max-w-4xl text-secondary">
    A dot is a quarter for which a firm's return names the government. A line joins one firm's
    quarters, dashed across a year or more without one: it does not say the firm was kept on in
    between. Firms go by the name the register gives them today, whatever it was then. Governments
    are in order of the first quarter named{#if listed}, and a government's firms in order of their
      first{/if}.
  </p>
</div>

<div
  class="font-chart relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  style:height="{height}px"
  bind:this={box}
  bind:clientWidth={width}
  role="grid"
  aria-roledescription="timeline"
  aria-activedescendant={active === undefined
    ? undefined
    : `${uid}-${active.kind}-${String(active.at)}`}
  aria-label="{clients.governments
    .length} governments named as clients on quarterly returns, a row each, with a dot for every quarter a firm names it, {formatQuarters(
    clients.first,
    clients.last,
  )}. The most: {peak}. Left and right arrow keys move between the dots, up and down between the governments; the table views have every row."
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
        data={[...clients.marks]}
        x={(m: Mark) => m.quarter + 0.5}
        {xDomain}
        padding={{ left, right, top: TOP, bottom: BOTTOM }}
      >
        <Svg>
          <defs>
            <!-- No returns shown: a hatch, which does not lean on how far a tint stands off the figure. -->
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

          <!-- The row the tooltip is about, the columns with the most governments, the years. -->
          {#if lit !== undefined}
            <rect
              x={-left}
              y={lit.top}
              width={left + plot + right}
              height={lit.height}
              fill={ink.wash}
            />
          {/if}
          {#each clients.peak.quarters as q (q)}
            <rect x={xs(q)} y="0" width={slot} height={tall} fill={ink.track} />
          {/each}
          {#each years as y (y.year)}
            {#if y.starts > clients.first}
              <line x1={xs(y.starts)} x2={xs(y.starts)} y1="0" y2={tall} stroke={ink.hairline} />
            {/if}
          {/each}
          {#each columns as c (c.x0)}
            <rect x={c.x0} y="0" width={c.x1 - c.x0} height={tall} fill="url(#{hatch})" />
          {/each}
          <Axis
            placement="bottom"
            rule
            tickMarks={false}
            ticks={years.filter((y) => y.named).map((y) => y.middle)}
            format={(middle: number) => String(quarterYear(Math.floor(middle)))}
            classes={{ tickLabel: "tick" }}
          />

          {#if !stacked}
            <text x={-left} y="-8" class="axis-title">Government</text>
          {/if}
          {#each notes.unshown as u (u.over)}
            <text x={u.x} y="-8" class="tick">{UNSHOWN}</text>
          {/each}
          {#if notes.peak.raised}
            <line
              x1={notes.peak.middle}
              x2={notes.peak.middle}
              y1="-20"
              y2="0"
              stroke={ink.mixed}
            />
          {/if}
          <text
            x={notes.peak.x}
            y={notes.peak.raised ? -25 : -8}
            class="mark-label"
            font-weight="600"
            fill={ink.primary}>{peak}</text
          >

          {#each rows as { g, line, name } (g.name)}
            <!-- A dotted leader from the name to its dots, which may be most of the plot away. -->
            <line x1="0" x2={plot} y1={line} y2={line} stroke={ink.axis} stroke-dasharray="1 5" />
            {#if stacked}
              <text
                y={name}
                class="mark-label"
                fill={g.quarters === 0 ? ink.secondary : ink.primary}
                >{g.name}<tspan dx="8" fill={ink.secondary}
                  >{listed ? through(g) : summary(g)}</tspan
                ></text
              >
            {:else}
              <text
                x={-12}
                y={line}
                dy="0.32em"
                text-anchor="end"
                class="mark-label"
                fill={g.quarters === 0 ? ink.secondary : ink.primary}>{g.name}</text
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
              stroke={ink.mixed}
              stroke-width={l.long ? 1 : 1.5}
              stroke-dasharray={l.long ? "4 3" : undefined}
            />
          {/each}
          {#each firms ?? [] as f (f.key)}
            <text x={f.x} y={f.y} class="mark-label" fill={ink.secondary}>{f.text}</text>
          {/each}
          {#each dots as d, i (i)}
            {#if d.on === "return"}
              <circle
                cx={d.cx}
                cy={d.cy}
                {r}
                fill={KINDS[d.kind].colour}
                stroke={ink.primary}
                stroke-width={r < 3.5 ? 0.75 : 1}
              />
            {:else}
              <circle
                cx={d.cx}
                cy={d.cy}
                r={r - 0.25}
                fill={ink.hollow}
                stroke={ink.primary}
                stroke-width={r < 3.5 ? 1.25 : 1.5}
              />
            {/if}
          {/each}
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

  <!-- The same rows for a screen reader: the arrow keys move its place among them. -->
  {#each rows as { g }, at (g.name)}
    <div role="row" class="sr-only">
      <span role="rowheader" id="{uid}-row-{at}"
        >{g.name}: {summary(g)}, {formatQuarters(g.first, g.last)}</span
      >
      {#each dots as d, i (i)}
        {#if d.row === at}
          <span role="gridcell" id="{uid}-mark-{i}"
            >{g.name}, {formatQuarter(d.quarter)}: {d.on === "return"
              ? `named by ${d.mark.firm} as ${d.mark.listed}`
              : `on no return; ${unreturnedText(d.off)}`}</span
          >
        {/if}
      {/each}
    </div>
  {/each}
  <div aria-hidden="true">
    {#if dot !== undefined}
      {@const g = governments[dot.row]}
      <Tip x={left + dot.cx} y={TOP + dot.cy} gap={r + 9} {width} {height}>
        <p class="text-[13px] font-semibold">{g?.name}</p>
        <p class="text-secondary">
          <span class={swatch} style:background-color={KINDS[dot.kind].colour}></span>{KINDS[
            dot.kind
          ].one}
        </p>
        <p class="mt-1">
          <span class="font-semibold">{formatQuarter(dot.quarter)}</span>
          <span class="text-secondary">{formatQuarterMonths(dot.quarter)}</span>
        </p>
        {#if dot.on === "return"}
          {@const former = g?.spans[dot.mark.span]?.formerly ?? []}
          <p class="max-w-64">
            <span class="text-secondary">Return of</span>
            {dot.mark.firm}<span class="text-secondary"
              >, as the register names it today{#each former as f (f.name)}; {formerly(
                  f,
                )}{/each}</span
            >
          </p>
          <p class="max-w-64">
            <span class="text-secondary">Client, as typed:</span> “{dot.mark.listed}”<span
              class="text-secondary"
              >, {dot.mark.among === 1
                ? "the only client"
                : `one of ${String(dot.mark.among)} clients`} on that return</span
            >
          </p>
          {#each clients.doubts.filter((d) => d.mark === dot.mark) as d (d.mark)}
            <p class="mt-1 max-w-64 text-secondary">
              In doubt: the list reads to us as {d.reads}.
            </p>
          {/each}
        {:else}
          <p class="max-w-64">
            <span class="font-semibold">On no return:</span>
            {unreturnedText(dot.off)}.
          </p>
          <p class="max-w-64">
            <span class="text-secondary">Client, as typed:</span> “{dot.off.listed}”
          </p>
        {/if}
      </Tip>
    {:else if row !== undefined}
      {@const g = row.g}
      {@const rings = clients.unreturned.filter((u) => governments[u.row] === g)}
      <Tip
        x={stacked ? Math.min(width / 3, textWidth(g.name) + 8) : left - 6}
        y={TOP + (stacked ? row.name - 4 : row.line)}
        gap={8}
        {width}
        {height}
      >
        <p class="text-[13px] font-semibold">{g.name}</p>
        <p class="text-secondary">
          <span class={swatch} style:background-color={KINDS[g.kind].colour}></span>{KINDS[g.kind]
            .one}
        </p>
        {#if g.quarters > 0}
          <p class="mt-1">
            Named for <span class="font-semibold">{plural(g.quarters, "quarter")}</span>,
            {formatQuarters(g.first, g.last)}
          </p>
          <table class="mt-1 tabular-nums">
            <tbody>
              {#each g.spans as span (span.id)}
                <tr class="align-top">
                  <td class="max-w-44 pr-3">{span.firm}</td>
                  <td class="pr-3 whitespace-nowrap">{formatQuarters(span.first, span.last)}</td>
                  <td class="text-right whitespace-nowrap text-secondary"
                    >{plural(span.on.length, "quarter")}</td
                  >
                </tr>
              {/each}
            </tbody>
          </table>
          <p class="mt-1 text-secondary">{g.names.length === 1 ? "Typed as" : "Typed as any of"}</p>
          {#each g.names as name (name)}
            <p class="max-w-72">“{name}”</p>
          {/each}
        {/if}
        {#each rings as u (u)}
          <p class="mt-1 max-w-72">
            <span class="font-semibold">On no return:</span>
            {unreturnedText(u)}.
          </p>
        {/each}
        {#if g.gloss !== ""}
          <p class="mt-1 max-w-72 text-secondary">{g.gloss}</p>
        {/if}
      </Tip>
    {/if}
  </div>
</div>

<div class="max-w-4xl space-y-0.5 text-xs text-secondary">
  {#each rule(clients) as part (part.lead)}
    <p><span class="font-semibold text-ink">{part.lead}:</span> {part.text}</p>
  {/each}
</div>
