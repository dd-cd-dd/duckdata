<script lang="ts">
  // The page's time series by quarter: two stepped bands, a quarter a step, so a list that appears
  // in one quarter is a cliff and not a slope. Policy Connect is the base, in its own colour, so its
  // list is read from zero; every other firm's declarations stand on it, and the top edge is the
  // total. As shares the same two bands fill the quarter. LayerChart lays out, draws the axes and
  // finds the quarter under the pointer; the bands and every word are plain SVG on scales of the
  // chart's own size.
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { TEXT } from "../../../font";
  import { ink, labelInk } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR, MISSING_QUARTER, MISSING_QUARTER_LABEL } from "../data";
  import {
    formatCount,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import MissingQuarter from "../MissingQuarter.svelte";
  import { ROOT } from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import { LINE, placeInside, placeNotes, spanOf, type Note, type PlacedNote } from "./labels";
  import type { Quarter, Register, Show } from "./load";
  import { said } from "./words";

  let { register, show }: { register: Register; show: Show } = $props();

  const BANDS = {
    policyConnect: { label: "Policy Connect", colour: COLOUR.policyConnect },
    others: { label: "All other firms", colour: COLOUR.named },
  } as const;
  const TITLES = {
    declarations: "Client declarations",
    share: "Share of the quarter's declarations",
  } as const satisfies Record<Show, string>;
  /** The chart's box with its key, where it has one. */
  const HEIGHT = 360;
  const KEY = 28;
  const LEFT = 40;
  /** Between the plot's right edge and the words on the last quarter, which stand beside it. */
  const BESIDE = 12;
  /** The narrowest plot that gives those words a line of their own; under it they take three. */
  const ROOMY = 480;
  /** The width of the wider axis title: mark-label px scaled to its size and weight. */
  const TITLE_WIDTH =
    Math.max(...Object.values(TITLES).map(textWidth)) * (TEXT.axisTitle / TEXT.markLabel) * 1.06;
  const UNPUBLISHED_WIDTH = textWidth(MISSING_QUARTER_LABEL);
  /** How far under the axis a year's tick reaches: the year is written beside it. */
  const YEAR_TICK = 14;

  /** A quarter's two bands, in the units of the y axis. */
  interface Stack {
    readonly policyConnect: readonly [from: number, to: number];
    readonly others: readonly [from: number, to: number];
  }
  /** A word or a figure lying on a band. */
  interface Label {
    readonly text: string;
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "middle";
    readonly fill: string;
  }
  interface Layout {
    readonly slot: number;
    readonly bands: { readonly policyConnect: string; readonly others: string };
    /** The y of each gridline, to draw again over the bands. */
    readonly grid: readonly number[];
    readonly labels: readonly Label[];
    /** The annotations that stand above the bands. */
    readonly notes: readonly PlacedNote[];
    /** The one beside the last quarter. */
    readonly end: PlacedNote;
    /** The unpublished quarter: the left of its slot, and where its label is centred. */
    readonly gap: { readonly x: number; readonly labelX: number };
  }

  const quarters = $derived(register.quarters);
  const first = $derived(quarters[0]?.quarter ?? 0);
  const latest = $derived(register.latest);
  const yTicks = $derived(
    show === "declarations"
      ? scaleLinear().domain([0, register.peak]).nice(4).ticks(4)
      : [0, 0.25, 0.5, 0.75, 1],
  );
  const yDomain = $derived<[number, number]>([0, yTicks.at(-1) ?? 1]);
  const stack = $derived(
    show === "declarations"
      ? (q: Quarter): Stack => ({
          policyConnect: [0, q.policyConnect],
          others: [q.policyConnect, q.total],
        })
      : (q: Quarter): Stack => ({ policyConnect: [0, q.share], others: [q.share, 1] }),
  );
  /** The quarters either side of the unpublished one: no band is drawn across it. */
  const runs = $derived(
    quarters
      .reduce<Quarter[][]>(
        (runs, q) => {
          if (q.missing) runs.push([]);
          else runs.at(-1)?.push(q);
          return runs;
        },
        [[]],
      )
      .filter((run) => run.length > 0),
  );

  // The room is settled here, from the chart's own width: the words on the last quarter stand
  // beside the plot, and the unpublished quarter is named over the plot where the axis title
  // leaves room, under the axis where not.
  let box = $state(0);
  const endLines = $derived.by(() => {
    const [when, names, part] = [
      `${formatQuarter(latest.quarter)}:`,
      `${formatCount(latest.policyConnect)} names,`,
      formatPercentWhole(latest.share),
    ];
    const one = `${when} ${names} ${part}`;
    return box - LEFT - textWidth(one) - BESIDE - 4 >= ROOMY ? [one] : [when, names, part];
  });
  const right = $derived(Math.ceil(Math.max(...endLines.map(textWidth))) + BESIDE + 4);
  const above = $derived.by(() => {
    const plot = Math.max(0, box - LEFT - right);
    const at = (MISSING_QUARTER - first + 0.5) * (plot / Math.max(1, quarters.length));
    return (
      at - UNPUBLISHED_WIDTH / 2 >= TITLE_WIDTH - LEFT + 16 &&
      at + UNPUBLISHED_WIDTH / 2 <= plot + right
    );
  });
  const padding = $derived({ left: LEFT, right, top: 32, bottom: above ? 26 : 44 });

  /** What stands above the bands, most wanted first: the arrival, then the pointer at the dip. */
  function notes(): Note[] {
    // The arrival carries the title's range, so both of its ends can be read in either view.
    const { arrival, dip, plateau } = register;
    const [when, from, to, part] = [
      `${formatQuarter(arrival.at.quarter)}:`,
      `from ${said(arrival.before)}`,
      `to ${formatCount(arrival.at.policyConnect)} names;`,
      `${formatPercentWhole(plateau.low)} to ${formatPercentWhole(plateau.high)} of each quarter to ${formatQuarter(plateau.to)}`,
    ];
    const after = quarters[dip.at.quarter - first + 1];
    return [
      {
        slot: arrival.at.quarter - first,
        side: "right",
        wordings: [
          [`${when} ${from} ${to} ${part}`],
          [`${when} ${from}`, `${to} ${part}`],
          [`${when} ${from}`, to, part],
          [when, from, to, part],
        ],
      },
      {
        slot: dip.at.quarter - first,
        side: after === undefined || dip.before.total <= after.total ? "left" : "right",
        wordings: [["see chart 7"]],
      },
    ];
  }

  /** The y of each gridline over the bands: every tick but the axis itself. */
  const gridOf = (ys: (v: number) => number): number[] =>
    yTicks.filter((t) => t > 0).map((t) => ys(t));

  /** Each slot's edge in px; the unpublished one is given an edge nothing fits against. */
  const edges = (
    height: number,
    y: (s: Stack) => number,
    missing: number,
  ): { ys: (v: number) => number; of: number[] } => {
    const ys = scaleLinear().domain(yDomain).range([height, 0]);
    return { ys, of: quarters.map((q) => (q.missing ? missing : ys(y(stack(q))))) };
  };

  /**
   * The words lying on the bands: as shares, Policy Connect's share of the quarter it arrives in,
   * under that corner of its band; and each band's name, in the middle of its tallest clear stretch.
   * A name that fits nowhere is missing from the list, and a key above the chart gives both.
   */
  function onBands(width: number, height: number): Label[] {
    const slot = width / quarters.length;
    if (slot <= 0 || height <= 0) return [];
    const { ys, of: boundary } = edges(height, (s) => s.policyConnect[1], height);
    const top = edges(height, (s) => s.others[1], height).of;
    const grid = gridOf(ys);
    const floor = quarters.map((q) => (q.missing ? 0 : height));
    const colours = {
      policyConnect: labelInk(BANDS.policyConnect.colour),
      others: labelInk(BANDS.others.colour),
    };

    // The figure keeps under the corner it speaks of: of its wordings, the first whose slots have
    // their tops within a line and a half of the arrival's.
    const { at } = register.arrival;
    const a = at.quarter - first;
    const figure = [`${formatQuarter(at.quarter)}: `, ""]
      .map((when) => {
        const text = `${when}${formatPercentWhole(at.share)}`;
        const b = Math.min(quarters.length, a + Math.ceil((textWidth(text) + 10) / slot));
        return { text, b, y: Math.max(...boundary.slice(a, b)) + LINE + 3 };
      })
      .find(({ y }) => show === "share" && y - (boundary[a] ?? 0) <= 2.5 * LINE + 3);
    const [b, y] = figure === undefined ? [a, 0] : [figure.b, figure.y];
    const figured = figure !== undefined;

    const own = placeInside(
      BANDS.policyConnect.label,
      slot,
      floor,
      boundary.map((edge, i) => (figured && i >= a && i < b ? y + 5 : edge)),
      grid,
    );
    // The other band's name stands over Policy Connect's where the band is tall enough there, so
    // the two read as one key; where not, in the middle of its own tallest stretch.
    const base = boundary.map((edge, i) => (quarters[i]?.missing === true ? 0 : edge));
    const span = spanOf(BANDS.others.label, slot);
    const over = own === undefined ? 0 : Math.max(0, Math.round(own[0] / slot - span / 2));
    const names = [
      { ...BANDS.policyConnect, fill: colours.policyConnect, at: own },
      {
        ...BANDS.others,
        fill: colours.others,
        at:
          (own === undefined
            ? undefined
            : placeInside(BANDS.others.label, slot, base, top, grid, over, over + span)) ??
          placeInside(BANDS.others.label, slot, base, top, grid),
      },
    ];
    return [
      ...(figure === undefined
        ? []
        : [
            {
              text: figure.text,
              x: a * slot + 5,
              y: figure.y,
              anchor: "start",
              fill: colours.policyConnect,
            } satisfies Label,
          ]),
      ...names.flatMap(({ label, fill, at }): Label[] =>
        at === undefined ? [] : [{ text: label, x: at[0], y: at[1], anchor: "middle", fill }],
      ),
    ];
  }

  function layout(width: number, height: number): Layout {
    const slot = width / quarters.length;
    const { ys, of: sky } = edges(height, (s) => s.others[1], -Infinity);
    const x = (q: Quarter): number => (q.quarter - first) * slot;
    /** One edge of a run of steps, left to right, or back again to close a band. */
    const edge = (run: readonly Quarter[], y: (s: Stack) => number, back: boolean): string =>
      (back ? run.toReversed() : run)
        .map((q, i) => {
          const [from, to] = back ? [x(q) + slot, x(q)] : [x(q), x(q) + slot];
          return `${i === 0 && !back ? "M" : "L"}${from.toFixed(1)},${ys(y(stack(q))).toFixed(1)}H${to.toFixed(1)}`;
        })
        .join("");
    const band = (pick: (s: Stack) => readonly [number, number]): string =>
      runs
        .map(
          (run) => `${edge(run, (s) => pick(s)[1], false)}${edge(run, (s) => pick(s)[0], true)}Z`,
        )
        .join("");

    // The words on the last quarter: beside the end of Policy Connect's band, and no lower than the axis.
    const [from, to] = stack(latest).policyConnect;
    const middle = ys((from + to) / 2);
    const more = (endLines.length - 1) * LINE;
    const centre = (MISSING_QUARTER - first + 0.5) * slot;
    return {
      slot,
      bands: { policyConnect: band((s) => s.policyConnect), others: band((s) => s.others) },
      grid: gridOf(ys),
      labels: onBands(width, height),
      // As shares the bands fill the plot, and nothing stands above them. As counts a note may
      // reach into the room over the plot, where the unpublished quarter is not named there.
      notes:
        show === "declarations"
          ? placeNotes(notes(), sky, slot, above ? 2 : -10, width + right)
          : [],
      end: {
        x: width + BESIDE,
        y: Math.min(middle + 4 - more / 2, height - 3 - more),
        lines: endLines,
        to: { x: width - 2, y: middle },
      },
      gap: {
        x: (MISSING_QUARTER - first) * slot,
        labelX: Math.max(
          UNPUBLISHED_WIDTH / 2 - LEFT + 2,
          Math.min(width + right - UNPUBLISHED_WIDTH / 2 - 2, centre),
        ),
      },
    };
  }

  /** Both names lie on their bands at any width the page has; a key says them where one cannot. */
  const keyed = $derived(
    box > 0 &&
      onBands(box - LEFT - right, HEIGHT - padding.top - padding.bottom).filter(
        (label) => label.anchor === "middle",
      ).length < Object.keys(BANDS).length,
  );

  const tipRows = (q: Quarter): TipRow[] =>
    q.missing
      ? []
      : [
          {
            label: BANDS.policyConnect.label,
            value: q.nil ? "nil return" : formatCount(q.policyConnect),
            colour: BANDS.policyConnect.colour,
          },
          {
            label: BANDS.others.label,
            value: formatCount(q.others),
            colour: BANDS.others.colour,
          },
          { label: "Total", value: formatCount(q.total) },
          { label: "Policy Connect's share", value: formatPercent(q.share) },
        ];
</script>

<div class="font-chart space-y-2" bind:clientWidth={box}>
  {#if keyed}
    <Key label="Whose declarations" items={[BANDS.policyConnect, BANDS.others]} />
  {/if}
  <div
    style:height="{keyed ? HEIGHT - KEY : HEIGHT}px"
    role="img"
    aria-label="Client declarations by quarter, {formatQuarter(first)} to {formatQuarter(
      latest.quarter,
    )}, as {show === 'declarations'
      ? 'counts'
      : 'shares of the quarter'}, in two stacked bands: Policy Connect's at the base and all other firms' above. Policy Connect goes from {said(
      register.arrival.before,
    )} to {formatCount(register.arrival.at.policyConnect)} names for {formatQuarter(
      register.arrival.at.quarter,
    )}, {formatPercent(register.arrival.at.share)} of the quarter, and has {formatCount(
      latest.policyConnect,
    )} of {formatCount(latest.total)} for {formatQuarter(
      latest.quarter,
    )}. The table view has every figure."
  >
    <Chart
      data={[...quarters]}
      x="quarter"
      xScale={scaleBand<number>()}
      y="total"
      {yDomain}
      {padding}
      tooltipContext={{ mode: "band" }}
    >
      {#snippet children({ context })}
        <Svg>
          <!-- Nothing is laid out in a box not yet measured, or one closed to no width. -->
          {#if context.width > 0 && context.height > 0}
            {@const at = layout(context.width, context.height)}
            {@const hovered = quarters.find((q) => q === context.tooltip.data)}
            <Axis
              placement="left"
              grid
              tickMarks={false}
              ticks={yTicks}
              format={show === "declarations" ? formatCount : (v: number) => formatPercentWhole(v)}
              classes={{ tickLabel: "tick" }}
            />
            <!--
              A tick where each year begins, at the left edge of its first quarter, and the year
              beside it; every second or fourth year where the slots are narrow. The axis takes a
              scale of its own for that: the chart's band scale would put a tick mid-quarter.
            -->
            {@const every = at.slot >= 9 ? 1 : at.slot >= 4.4 ? 2 : 4}
            <Axis
              placement="bottom"
              rule
              scale={scaleLinear()
                .domain([first, first + quarters.length])
                .range([0, context.width])}
              ticks={quarters
                .map((q) => q.quarter)
                .filter((q) => q % 4 === 0 && Math.floor(q / 4) % every === 0)}
              format={(q: number) => String(Math.floor(q / 4))}
              tickLength={YEAR_TICK}
              tickLabelProps={{ textAnchor: "start", dx: 4, dy: 6 }}
              classes={{ tickLabel: "tick" }}
            />
            <text x={-padding.left} y="-14" class="axis-title">{TITLES[show]}</text>

            <path
              d={at.bands.policyConnect}
              fill={BANDS.policyConnect.colour}
              shape-rendering="crispEdges"
            />
            <path d={at.bands.others} fill={BANDS.others.colour} shape-rendering="crispEdges" />
            <!-- The gridlines again, in the background's colour, so they show on the bands alone. -->
            {#each at.grid as y (y)}
              <line
                x1="0"
                x2={context.width}
                y1={y}
                y2={y}
                stroke={ink.surface}
                stroke-opacity="0.45"
              />
            {/each}

            <!-- The quarter never published: no band crosses it. -->
            <MissingQuarter
              x={at.gap.x}
              width={at.slot}
              height={context.height}
              labelX={at.gap.labelX}
              labelY={above ? -6 : context.height + 38}
            />

            {#if hovered !== undefined}
              {@const top = hovered.missing
                ? 0
                : scaleLinear().domain(yDomain).range([context.height, 0])(
                    stack(hovered).others[1],
                  )}
              <rect
                x={(hovered.quarter - first) * at.slot}
                y={top}
                width={at.slot}
                height={context.height - top}
                fill="none"
                stroke={ink.primary}
                pointer-events="none"
              />
            {/if}

            {#each at.labels as label (label.text)}
              <text
                x={label.x}
                y={label.y}
                text-anchor={label.anchor}
                class="mark-label"
                fill={label.fill}
                pointer-events="none">{label.text}</text
              >
            {/each}
            {#each [...at.notes, at.end] as note (note.lines.join(" "))}
              <Annotation x={note.x} y={note.y} text={note.lines} to={note.to} />
            {/each}
          {/if}
        </Svg>
        <Tooltip.Root classes={ROOT}>
          {#snippet children({ data }: { data: Quarter })}
            <TipRows
              title={data.missing ? MISSING_QUARTER_LABEL : formatQuarter(data.quarter)}
              rows={tipRows(data)}
            />
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  </div>
</div>
