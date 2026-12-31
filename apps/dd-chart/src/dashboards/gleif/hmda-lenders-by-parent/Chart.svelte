<script lang="ts">
  // A row a group: a blue dot for each lender at the records it filed, on a log scale, and an orange
  // dot at their sum, joined by a hairline. The most lenders come first. One lender that names no
  // parent, though it is known to be a drawn group's, is a hollow ring on that group's row: without
  // it the row misleads. On a phone a row's name stands over its dots, which take the whole width.
  import { scaleLog } from "d3-scale";
  import { Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { dismiss } from "../dismiss";
  import { formatCompact, formatCount, spoken, textWidth, type TipRow } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import type { Group, Lender, Lenders } from "./load";

  let { drawn: groups, filers, year }: Lenders = $props();

  let width = $state(0);
  /** A row's name stands over its dots rather than beside them. */
  const stacked = $derived(width < 640);
  const R = $derived(stacked ? 3.5 : 4.5);
  const SUM_R = $derived(R + 2.5);

  // Down the chart: the axis title, the ticks' numbers and the columns' heads, the rows, and on a
  // phone, where the first ticks are off the screen by the last row, their numbers again.
  const TOP = 40;
  const ROW = $derived(stacked ? 42 : 27);
  /** From a row's top to the line its dots stand on. */
  const LINE = $derived(stacked ? 29 : ROW / 2);
  const floor = $derived(TOP + groups.length * ROW);
  const height = $derived(floor + (stacked ? 18 : 2));

  // Across it: the names, the plot, and the columns of lenders and of their sum.
  const SUM_WIDTH = 62;
  const left = $derived(
    stacked ? SUM_R + 1 : Math.ceil(Math.max(0, ...groups.map((g) => textWidth(g.name)))) + 14,
  );
  const right = $derived(
    Math.max(left + 1, width - (stacked ? SUM_R + 1 : SUM_WIDTH + textWidth("Lenders") + 20)),
  );
  /** Every mark's value; the scale runs from a little under the least to a little over the most. */
  const values = $derived(
    groups.flatMap((g) => [g.sum, g.untied?.records ?? g.sum, ...g.lenders.map((l) => l.records)]),
  );
  const x = $derived(
    scaleLog()
      .domain([Math.min(...values) * 0.85, Math.max(...values) * 1.1])
      .range([left, right]),
  );

  interface Mark {
    /** None for the group's sum. */
    readonly lender?: Lender;
    readonly cx: number;
    readonly cy: number;
  }
  /**
   * The rows with their dots placed: each at its records, and moved up or down, never along, off the
   * dots already there, so that all of a row's lenders can be counted. The largest is placed first.
   */
  const rows = $derived(
    groups.map((group, i) => {
      const cy = TOP + i * ROW + LINE;
      const dots = group.lenders.reduce<Required<Mark>[]>((placed, lender) => {
        const cx = x(lender.records);
        const room = (dy: number): number =>
          Math.min(Infinity, ...placed.map((p) => Math.hypot(p.cx - cx, p.cy - cy - dy)));
        const tries = [0, -2 * R - 0.5, 2 * R + 0.5];
        const dy =
          tries.find((t) => room(t) >= 2 * R + 0.25) ??
          tries.reduce((best, t) => (room(t) > room(best) ? t : best), 0);
        return [...placed, { lender, cx, cy: cy + dy }];
      }, []);
      const sum: Mark = { cx: x(group.sum), cy };
      const { untied } = group;
      const ring = untied && { lender: untied, cx: x(untied.records), cy };
      /** As the arrow keys go: the lenders from the fewest records to the most, the sum, the ring. */
      const marks: readonly Mark[] = [...dots.toReversed(), sum, ...(ring ? [ring] : [])];
      return { group, top: TOP + i * ROW, cy, sum, dots, ring, marks };
    }),
  );

  /** What the pointer or the arrow keys are on: a row, and one of its `marks`. */
  let at = $state.raw<{ readonly row: number; readonly mark: number }>();
  let box = $state<HTMLElement>();
  const lit = $derived.by(() => {
    const row = rows[at?.row ?? -1];
    const mark = row?.marks[at?.mark ?? -1];
    if (row === undefined || mark === undefined) return undefined;
    const { group } = row;
    const { lender } = mark;
    return {
      ...mark,
      row,
      title: lender?.name ?? group.name,
      rows: lender ? lenderRows(group, lender) : groupRows(group),
    };
  });

  /** The mark under the pointer, or else the sum of the row it is in. */
  function point(e: PointerEvent) {
    if (box === undefined) return;
    const { left: x0, top: y0 } = box.getBoundingClientRect();
    const [px, py] = [e.clientX - x0, e.clientY - y0];
    const i = Math.floor((py - TOP) / ROW);
    const row = rows[i];
    if (row === undefined) {
      at = undefined;
      return;
    }
    const far = row.marks.map((m) => Math.hypot(m.cx - px, m.cy - py));
    const least = Math.min(...far);
    at = { row: i, mark: least <= R + 5 ? far.indexOf(least) : row.marks.indexOf(row.sum) };
  }
  /** Up and down go from group to group, at its sum; left and right along the marks of a row. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") at = undefined;
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    const along = at !== undefined && (e.key === "ArrowLeft" || e.key === "ArrowRight");
    const i = at === undefined ? 0 : at.row + (along ? 0 : step);
    const row = rows[i];
    if (row === undefined) return;
    const mark = along && at !== undefined ? at.mark + step : row.marks.indexOf(row.sum);
    if (mark in row.marks) at = { row: i, mark };
  }

  const groupRows = (g: Group): TipRow[] => [
    { label: "Lenders tied to it", value: formatCount(g.lenders.length), colour: COLOUR.entity },
    { label: "Sum of their records", value: formatCount(g.sum), colour: COLOUR.parent },
    ...g.lenders.slice(0, 3).map((l) => ({ label: l.name, value: formatCount(l.records) })),
    ...(g.untied
      ? [{ label: `${g.untied.name}, not in the sum`, value: formatCount(g.untied.records) }]
      : []),
  ];
  const lenderRows = (g: Group, l: Lender): TipRow[] => [
    {
      label: `Records filed for ${String(year)}`,
      value: formatCount(l.records),
      ...(l === g.untied ? {} : { colour: COLOUR.entity }),
    },
    { label: "Rank by records", value: `${formatCount(l.rank)} of ${formatCount(filers)}` },
    {
      label:
        l === g.untied
          ? `Belongs to ${g.name}, but tells GLEIF that its parent does not consent to an LEI.`
          : l.lei === g.lei
            ? "The group’s parent itself."
            : `Names ${g.name} as its ultimate parent.`,
    },
  ];
</script>

<div class="font-chart space-y-3">
  <Key
    label="What the marks are"
    mark="dot"
    items={[
      {
        label: "A lender",
        colour: COLOUR.entity,
        gloss: "One LEI that filed HMDA data; dots that would overlap are moved up or down",
      },
      {
        label: "A group’s sum",
        colour: COLOUR.parent,
        gloss: "The records of the lenders that name this ultimate parent, not of its whole group",
      },
      {
        label: "Names no parent",
        colour: ink.mixed,
        mark: "ring",
        gloss:
          "A lender known to be the group’s that names no parent in GLEIF, so is not in the sum; only the largest is drawn",
      },
    ]}
  />
  <!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
  <div
    class="relative touch-pan-y outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
    style:height="{height}px"
    bind:this={box}
    {@attach dismiss(() => (at = undefined))}
    bind:clientWidth={width}
    role="application"
    aria-label="{groups.length} groups of mortgage lenders, a row each, with a dot for every lender by the records it filed for {year} on a log scale and one for their sum. Up and down arrows move between groups, left and right between lenders; the table view has every one."
    tabindex="0"
    onpointermove={point}
    onpointerdown={point}
    onpointerleave={(e) => {
      if (e.pointerType === "mouse") at = undefined;
    }}
    {onkeydown}
    onblur={() => (at = undefined)}
  >
    {#if width > 0}
      <Chart padding={{ left: 0, right: 0, top: 0, bottom: 0 }}>
        <Svg>
          <text x={stacked ? 0 : left} y="13" class="axis-title"
            >Mortgage records filed for {year} (log scale)</text
          >
          {#if !stacked}
            <text x={width - SUM_WIDTH} y={TOP - 8} text-anchor="end" class="tick">Lenders</text>
            <text x={width} y={TOP - 8} text-anchor="end" class="tick">Sum</text>
          {/if}

          {#if lit !== undefined}
            <rect x="0" y={lit.row.top} {width} height={ROW} fill={ink.wash} />
          {/if}
          {#each x.ticks(3) as v (v)}
            <line x1={x(v)} x2={x(v)} y1={TOP} y2={floor} stroke={ink.hairline} />
            {#each stacked ? [TOP - 8, floor + 14] : [TOP - 8] as y (y)}
              <text x={x(v)} {y} text-anchor="middle" class="tick">{formatCompact(v)}</text>
            {/each}
          {/each}

          {#each rows as row (row.group.lei)}
            {@const g = row.group}
            {#if stacked}
              <text
                x="0"
                y={row.top + 13}
                class="mark-label"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke"
                >{g.name}, {formatCount(g.lenders.length)}{g === groups[0] ? " lenders" : ""}</text
              >
            {:else}
              <text
                x={left - 14}
                y={row.cy}
                dy="0.32em"
                text-anchor="end"
                class="mark-label"
                fill={ink.primary}>{g.name}</text
              >
              <text
                x={width - SUM_WIDTH}
                y={row.cy}
                dy="0.32em"
                text-anchor="end"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(g.lenders.length)}</text
              >
              <text
                x={width}
                y={row.cy}
                dy="0.32em"
                text-anchor="end"
                class="mark-label tabular-nums"
                fill={ink.primary}>{formatCount(g.sum)}</text
              >
            {/if}
            <line x1={row.marks[0]?.cx} x2={row.sum.cx} y1={row.cy} y2={row.cy} stroke={ink.axis} />
            <!-- The sum lies under its lenders: where one lender is most of it, both still show. -->
            <circle cx={row.sum.cx} cy={row.cy} r={SUM_R} fill={COLOUR.parent} />
            {#each row.dots as d (d.lender.lei)}
              <circle
                cx={d.cx}
                cy={d.cy}
                r={R}
                fill={COLOUR.entity}
                stroke={ink.surface}
                stroke-width="0.75"
              />
            {/each}
            {#if row.ring !== undefined}
              <circle
                cx={row.ring.cx}
                cy={row.ring.cy}
                r={R}
                fill={ink.surface}
                stroke={ink.mixed}
                stroke-width="2"
              />
              <Annotation
                x={stacked ? width - 4 : row.ring.cx - R - 22}
                y={stacked ? row.top + 13 : row.cy - 3}
                anchor="end"
                text={stacked
                  ? "Newrez is Rithm’s but names no parent"
                  : ["Newrez is Rithm’s", "but names no parent"]}
                to={{
                  x: row.ring.cx - (stacked ? 0 : R + 1),
                  y: row.cy - (stacked ? R + 1 : 0),
                }}
              />
            {/if}
          {/each}

          {#if lit !== undefined}
            <circle
              cx={lit.cx}
              cy={lit.cy}
              r={(lit.lender === undefined ? SUM_R : R) + 2}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
        </Svg>
      </Chart>

      <p class="sr-only" role="status">{lit ? spoken(lit.title, lit.rows) : ""}</p>
      {#if lit !== undefined}
        {@const { row } = lit}
        <!-- On a phone there is no room beside a mark: under its row, or over it in the lower half. -->
        {@const below = row.cy <= height / 2}
        {@const from = stacked && below ? row.top + ROW + 2 : 0}
        {@const to = stacked && !below ? row.top - 2 : height}
        <div class="absolute inset-x-0" style:top="{from}px">
          <Tip x={lit.cx} y={lit.cy - from} gap={SUM_R + 9} {width} height={to - from}>
            <TipRows title={lit.title} rows={lit.rows} />
          </Tip>
        </div>
      {/if}
    {/if}
  </div>
</div>
