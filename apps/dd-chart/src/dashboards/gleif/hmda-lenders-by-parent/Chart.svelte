<script lang="ts">
  // A row a group: a blue dot for each lender at the records it filed, on a log scale, and an orange
  // dot at their sum, joined by a hairline. The most lenders come first. One lender that names no
  // parent, though it is known to be a drawn group's, is a hollow ring on that group's row: without
  // it the row misleads. On a phone a row's name stands over its dots, which take the whole width.
  // LayerChart holds the drawing; the marks are plain SVG on a scale of the chart's own width.
  import { scaleLog } from "d3-scale";
  import { Chart, Svg } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR } from "../data";
  import { formatCompact, formatCount, textWidth } from "../format";
  import Key from "../Key.svelte";
  import Tip from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { YEAR, type Group, type Lender } from "./load";

  let {
    groups,
    filers,
  }: {
    groups: readonly Group[];
    /** The lenders that filed for the year, which a rank is among. */
    filers: number;
  } = $props();

  let width = $state(0);
  /** A row's name stands over its dots rather than beside them. */
  const stacked = $derived(width < 640);
  const R = $derived(stacked ? 3.5 : 4.5);
  const SUM_R = $derived(R + 2.5);
  const TICKS = [100, 1_000, 10_000, 100_000] as const;

  // Down the chart: the axis title, the ticks' numbers and the columns' heads, the rows, and on a
  // phone, where the first ticks are off the screen by the last row, their numbers again.
  const TOP = 40;
  const ROW = $derived(stacked ? 42 : 27);
  /** From a row's top to the line its dots stand on. */
  const LINE = $derived(stacked ? 29 : ROW / 2);
  const floor = $derived(TOP + groups.length * ROW);
  const height = $derived(floor + (stacked ? 18 : 2));

  // Across it: the names, the plot, and the columns of lenders and of their sum.
  const HEADS = { lenders: "Lenders", sum: "Sum" } as const;
  const SUM_WIDTH = 62;
  const left = $derived(
    stacked ? SUM_R + 1 : Math.ceil(Math.max(0, ...groups.map((g) => textWidth(g.name)))) + 14,
  );
  const right = $derived(
    Math.max(left + 1, width - (stacked ? SUM_R + 1 : SUM_WIDTH + textWidth(HEADS.lenders) + 20)),
  );
  /** Every mark's value; the scale runs from a little under the least to a little over the most. */
  const values = $derived(
    groups.flatMap((g) => [
      g.sum,
      ...g.lenders.map((l) => l.records),
      ...(g.untied === undefined ? [] : [g.untied.records]),
    ]),
  );
  const x = $derived(
    scaleLog()
      .domain([Math.min(...values) * 0.85, Math.max(...values) * 1.1])
      .range([left, right]),
  );

  interface Dot {
    readonly lender: Lender;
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
      const dots = group.lenders.reduce<Dot[]>((placed, lender) => {
        const cx = x(lender.records);
        const room = (dy: number): number =>
          Math.min(Infinity, ...placed.map((p) => Math.hypot(p.cx - cx, p.cy - cy - dy)));
        const tries = [0, -2 * R - 0.5, 2 * R + 0.5];
        const dy =
          tries.find((t) => room(t) >= 2 * R + 0.25) ??
          tries.reduce((best, t) => (room(t) > room(best) ? t : best), 0);
        return [...placed, { lender, cx, cy: cy + dy }];
      }, []);
      const ring =
        group.untied === undefined
          ? undefined
          : { lender: group.untied, cx: x(group.untied.records), cy };
      return { group, top: TOP + i * ROW, cy, sum: x(group.sum), dots, ring };
    }),
  );

  const ordinal = new Intl.PluralRules("en-GB", { type: "ordinal" });
  const SUFFIX: Readonly<Record<Intl.LDMLPluralRule, string>> = {
    zero: "th",
    one: "st",
    two: "nd",
    few: "rd",
    many: "th",
    other: "th",
  };
  /** The words on the ring, in the fullest form its row has room for: beside it, or on a phone over it. */
  const note = $derived.by(() => {
    const row = rows.find((r) => r.ring !== undefined);
    if (row?.ring === undefined) return undefined;
    const { lender, cx, cy } = row.ring;
    const place = `${formatCount(lender.rank)}${SUFFIX[ordinal.select(lender.rank)]}`;
    const owner = `${row.group.name.split(" ")[0] ?? row.group.name}’s`;
    const forms = [
      `${lender.name}, ${place} largest by records, is ${owner} but names no parent`,
      `${lender.name}, ${place} largest, is ${owner} but names no parent`,
      `${lender.name} is ${owner} but names no parent`,
      `${owner} ${lender.name} names no parent`,
    ];
    const at = stacked ? { x: width - 4, y: row.top + 13 } : { x: cx - R - 22, y: cy + 4 };
    const from = stacked ? textWidth(heading(row.group)) + 14 : row.sum + SUM_R + 8;
    const text = forms.find((f) => textWidth(f) <= at.x - from) ?? lender.name;
    return { ...at, text, to: { x: cx - (stacked ? 0 : R + 1), y: cy - (stacked ? R + 1 : 0) } };
  });
  /** A stacked row's name with its number of lenders, which has no column there: the first says of what. */
  const heading = (g: Group): string =>
    `${g.name}, ${formatCount(g.lenders.length)}${g === groups[0] ? " lenders" : ""}`;

  // What the pointer or the arrow keys are on: a row, and one of its lenders or, with none, the group.
  interface At {
    readonly row: number;
    readonly lender: Lender | undefined;
  }
  let at = $state.raw<At>();
  let box = $state<HTMLElement>();
  /** The row pointed at, and the mark: a lender's, or the sum's. */
  const lit = $derived.by(() => {
    const row = at === undefined ? undefined : rows[at.row];
    if (at === undefined || row === undefined) return undefined;
    const lei = at.lender?.lei;
    const dot = [...row.dots, ...(row.ring === undefined ? [] : [row.ring])].find(
      (d) => d.lender.lei === lei,
    );
    return { row, dot, cx: dot?.cx ?? row.sum, cy: dot?.cy ?? row.cy };
  });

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
    const nearest = [...row.dots, ...(row.ring === undefined ? [] : [row.ring])]
      .map((d) => ({ lender: d.lender, far: Math.hypot(d.cx - px, d.cy - py) }))
      .filter((n) => n.far <= R + 5)
      .toSorted((a, b) => a.far - b.far)[0];
    // The sum's dot is hit before a lender's that is no nearer.
    const toSum = Math.hypot(row.sum - px, row.cy - py);
    at = {
      row: i,
      lender: nearest === undefined || toSum < nearest.far ? undefined : nearest.lender,
    };
  }
  /** Up and down go from group to group; left and right along the marks of a row, the sum among them. */
  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape" && at !== undefined) {
      at = undefined;
      e.preventDefault();
      return;
    }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    if (at === undefined) {
      at = { row: 0, lender: undefined };
      return;
    }
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      at = { row: Math.max(0, Math.min(rows.length - 1, at.row + step)), lender: undefined };
      return;
    }
    const group = groups[at.row];
    if (group === undefined) return;
    // From the least to the most records, as they lie on the axis: the sum is over its lenders.
    const marks = [
      ...group.lenders.toReversed(),
      undefined,
      ...(group.untied === undefined ? [] : [group.untied]),
    ];
    const lei = at.lender?.lei;
    const now = marks.findIndex((m) => m?.lei === lei);
    at = {
      row: at.row,
      lender: marks[Math.max(0, Math.min(marks.length - 1, now + step))],
    };
  }
  /** A tap anywhere else puts the tooltip away, as leaving does for a mouse. */
  function away(e: PointerEvent) {
    if (!(e.target instanceof Node) || box?.contains(e.target) !== true) at = undefined;
  }

  const groupRows = (g: Group): TipRow[] => {
    const [largest, second] = g.lenders;
    const least = g.lenders.at(-1) ?? second;
    return [
      { label: "Lenders tied to it", value: formatCount(g.lenders.length), colour: COLOUR.entity },
      { label: "Sum of their records", value: formatCount(g.sum), colour: COLOUR.parent },
      { label: largest.name, value: formatCount(largest.records) },
      g.lenders.length === 2
        ? { label: second.name, value: formatCount(second.records) }
        : {
            label: `The other ${formatCount(g.lenders.length - 1)}`,
            value: `${formatCount(least.records)} to ${formatCount(second.records)}`,
          },
      ...(g.untied === undefined
        ? []
        : [
            {
              label: `${g.untied.name}, not in the sum`,
              value: formatCount(g.untied.records),
            },
          ]),
    ];
  };
  const lenderRows = (g: Group, l: Lender): TipRow[] => [
    {
      label: `Records filed for ${String(YEAR)}`,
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

<svelte:document onpointerdown={away} />

{#snippet tip(row: (typeof rows)[number], lender: Lender | undefined)}
  {#if lender === undefined}
    <TipRows title={row.group.name} rows={groupRows(row.group)} />
  {:else}
    <TipRows title={lender.name} rows={lenderRows(row.group, lender)} />
  {/if}
{/snippet}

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
    bind:clientWidth={width}
    role="application"
    aria-label="{groups.length} groups of mortgage lenders, a row each, with a dot for every lender by the records it filed for {YEAR} on a log scale and one for their sum. Up and down arrows move between groups, left and right between lenders; the table view has every one."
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
            >Mortgage records filed for {YEAR} (log scale)</text
          >
          {#if !stacked}
            <text x={width - SUM_WIDTH} y={TOP - 8} text-anchor="end" class="tick"
              >{HEADS.lenders}</text
            >
            <text x={width} y={TOP - 8} text-anchor="end" class="tick">{HEADS.sum}</text>
          {/if}

          {#if lit !== undefined}
            <rect x="0" y={lit.row.top} {width} height={ROW} fill={ink.wash} />
          {/if}
          {#each TICKS as v (v)}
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
                paint-order="stroke">{heading(g)}</text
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
            <line
              x1={x((g.lenders.at(-1) ?? g.lenders[1]).records)}
              x2={row.sum}
              y1={row.cy}
              y2={row.cy}
              stroke={ink.axis}
            />
            <!-- The sum lies under its lenders: where one lender is most of it, both still show. -->
            <circle cx={row.sum} cy={row.cy} r={SUM_R} fill={COLOUR.parent} />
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
            {/if}
          {/each}

          {#if note !== undefined}
            <Annotation x={note.x} y={note.y} anchor="end" text={note.text} to={note.to} />
          {/if}
          {#if lit !== undefined}
            <circle
              cx={lit.cx}
              cy={lit.cy}
              r={(lit.dot === undefined ? SUM_R : R) + 2}
              fill="none"
              stroke={ink.primary}
              stroke-width="1.5"
            />
          {/if}
        </Svg>
      </Chart>

      {#if lit !== undefined}
        {#if stacked}
          <!-- No room beside a mark: under its row, or over it in the lower half. -->
          {@const below = lit.row.top + ROW / 2 <= height / 2}
          {@const from = below ? lit.row.top + ROW + 2 : 0}
          <div class="absolute inset-x-0" style:top="{from}px">
            <Tip
              x={0}
              y={below ? 0 : lit.row.top - 2}
              gap={0}
              {width}
              height={below ? height - from : lit.row.top - 2}
            >
              {@render tip(lit.row, lit.dot?.lender)}
            </Tip>
          </div>
        {:else}
          <Tip x={lit.cx} y={lit.cy} gap={SUM_R + 9} {width} {height}>
            {@render tip(lit.row, lit.dot?.lender)}
          </Tip>
        {/if}
      {/if}
    {/if}
  </div>
</div>
