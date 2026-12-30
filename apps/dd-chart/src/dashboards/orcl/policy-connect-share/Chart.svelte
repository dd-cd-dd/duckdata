<script lang="ts">
  // Two stepped bands, a quarter a step, so a list that appears in one quarter is a cliff and not a
  // slope: all other firms' client rows in grey and Policy Connect's in the one hue. As rows the grey
  // is the base and Policy Connect sits on it; as shares Policy Connect is on the axis, so its share
  // reads off it. The line of the largest other list is named on the plot where there is room, and by
  // a key above it where not. LayerChart lays out, draws the axes and finds the quarter under the
  // pointer; the bands, the line and every word are plain SVG on scales of the chart's own size.
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink, labelInk, palette } from "../../../palette";
  import { MISSING_QUARTER } from "../data";
  import {
    formatCount,
    formatPercent,
    formatQuarter,
    formatQuarterMonths,
    plural,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import { OTHERS } from "../neutral";
  import { ROOT } from "../Tip.svelte";
  import { LINE, placeInside, placeNotes, type Note, type PlacedNote } from "./labels";
  import type { Quarter, Register, Show } from "./load";
  import { was } from "./words";

  let { register, show }: { register: Register; show: Show } = $props();

  const ACCENT = palette.categorical[0];
  /** The ink of whatever lies on a band: both fills are light in either scheme. */
  const ON_FILL = labelInk(ACCENT);
  const NAME = "Policy Connect";
  const LINE_NAME = "largest list of any other firm";
  const HEIGHT = 360;
  const UNPUBLISHED = `${formatQuarter(MISSING_QUARTER)} not published`;

  /** A quarter's two bands and the line, in the units of the y axis. */
  interface Stack {
    readonly policyConnect: readonly [from: number, to: number];
    readonly others: readonly [from: number, to: number];
    readonly line: number;
  }
  /** A word or two lying on a band. */
  interface Label {
    readonly text: string;
    readonly x: number;
    readonly y: number;
    readonly anchor: "start" | "middle" | "end";
  }
  interface Layout {
    readonly slot: number;
    readonly bands: { readonly policyConnect: string; readonly others: string };
    readonly line: string;
    /** The y of each gridline, to draw again over the bands. */
    readonly grid: readonly number[];
    readonly notes: readonly PlacedNote[];
    readonly labels: readonly Label[];
    /** The unpublished quarter: the left of its slot, and whether its label fits upright inside it. */
    readonly gap: { readonly x: number; readonly inside: boolean };
  }

  const quarters = $derived(register.quarters);
  const first = $derived(quarters[0]?.quarter ?? 0);
  const yTicks = $derived(
    show === "rows"
      ? scaleLinear().domain([0, register.peak]).nice(4).ticks(4)
      : [0, 0.25, 0.5, 0.75, 1],
  );
  const yDomain = $derived<[number, number]>([0, yTicks.at(-1) ?? 1]);
  /** A value of the y axis, in full. */
  const exact = $derived(show === "rows" ? formatCount : (v: number): string => formatPercent(v));
  const stack = $derived(
    show === "rows"
      ? (q: Quarter): Stack => ({
          others: [0, q.others],
          policyConnect: [q.others, q.total],
          line: q.largest,
        })
      : (q: Quarter): Stack => ({
          policyConnect: [0, q.share],
          others: [q.share, 1],
          line: q.largestShare,
        }),
  );
  /** The quarters either side of the unpublished one: no band or line is drawn across it. */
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

  /** What stands above the bands, most wanted first, each said more narrowly where it must be. */
  function notes(named: boolean): Note[] {
    const { arrival, fall, plateau, latest } = register;
    const slot = (q: Quarter): number => q.quarter - first;
    const [jump, part] = [
      `from ${was(arrival)} to ${formatCount(arrival.at.policyConnect)} clients,`,
      `${formatPercent(arrival.at.share)} of the quarter's rows`,
    ];
    const [when, lead] = [formatQuarter(arrival.at.quarter), named ? "" : `${NAME}, `];
    const last = `${formatQuarter(latest.quarter)}: `;
    return show === "rows"
      ? [
          {
            slot: slot(arrival.at),
            anchor: "start",
            wordings: [
              [`${lead}${when}: ${jump}`, part],
              [`${lead}${when}:`, jump, part],
            ],
          },
          {
            slot: slot(latest),
            anchor: "end",
            wordings: [
              [
                `${last}${formatCount(latest.policyConnect)} clients, ${formatPercent(latest.share)} of the quarter's rows`,
              ],
              [
                `${last}${formatCount(latest.policyConnect)} clients, ${formatPercent(latest.share)}`,
              ],
            ],
          },
          {
            slot: slot(fall.at),
            anchor: "end",
            wordings: [
              [
                `${formatQuarter(fall.at.quarter)}: its list falls from ${formatCount(fall.before.policyConnect)} to ${formatCount(fall.at.policyConnect)}`,
              ],
              [
                `${formatQuarter(fall.at.quarter)}: its list falls`,
                `from ${formatCount(fall.before.policyConnect)} to ${formatCount(fall.at.policyConnect)}`,
              ],
            ],
          },
        ]
      : [
          {
            slot: slot(arrival.at),
            anchor: "start",
            wordings: [
              [
                `${when} to ${formatQuarter(plateau.to)}: ${formatPercent(plateau.low, 0)} to ${formatPercent(plateau.high, 0)} of every quarter's rows`,
              ],
              [
                `${when} to ${formatQuarter(plateau.to)}:`,
                `${formatPercent(plateau.low, 0)} to ${formatPercent(plateau.high, 0)} of`,
                "every quarter's rows",
              ],
            ],
          },
          {
            slot: slot(latest),
            anchor: "end",
            wordings: [
              [
                `${last}${formatPercent(latest.share)}; the largest other list is ${formatPercent(latest.largestShare)}`,
              ],
              [
                `${last}${formatPercent(latest.share)};`,
                "largest other",
                `list: ${formatPercent(latest.largestShare)}`,
              ],
            ],
          },
        ];
  }

  /**
   * The line's name, standing on the line before the long list arrives: where those quarters are
   * wide enough to hold it and the grey over the line is tall enough. Where not, a key says it.
   */
  function lineName(width: number, height: number): Label | undefined {
    const slot = width / quarters.length;
    if (slot <= 0) return undefined;
    const ys = scaleLinear().domain(yDomain).range([height, 0]);
    const under = quarters.slice(0, Math.ceil((textWidth(LINE_NAME) + 8) / slot));
    const y = Math.min(...under.map((q) => ys(stack(q).line))) - 5;
    return under.length <= register.arrival.at.quarter - first &&
      y - LINE >= Math.max(...under.map((q) => ys(stack(q).others[1])))
      ? { text: LINE_NAME, x: 4, y, anchor: "start" }
      : undefined;
  }

  function layout(width: number, height: number): Layout {
    const slot = width / quarters.length;
    const ys = scaleLinear().domain(yDomain).range([height, 0]);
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
    /** Each slot's edges in px; the unpublished one is given edges nothing fits between. */
    const edges = (y: (s: Stack) => number, missing: number): number[] =>
      quarters.map((q) => (q.missing ? missing : ys(y(stack(q)))));

    // The line's own figures: where the long list arrives, and at the end where nothing else is.
    const figure = (q: Quarter, anchor: "start" | "end"): Label => {
      const text = exact(stack(q).line);
      const [a, b] = [q.quarter - first, Math.ceil(textWidth(text) / slot)];
      const under = quarters.slice(
        anchor === "start" ? a : a - b + 1,
        anchor === "start" ? a + b : a + 1,
      );
      return {
        text,
        x: anchor === "start" ? x(q) + 5 : x(q) + slot - 2,
        y: Math.min(...under.map((u) => ys(stack(u).line))) - 5,
        anchor,
      };
    };
    const figures = [
      figure(register.arrival.at, "start"),
      ...(show === "rows" ? [figure(register.latest, "end")] : []),
    ];

    // Policy Connect's name lies in its band where that is tall enough; where not, the first note says it.
    const within = placeInside(
      NAME,
      slot,
      show === "rows"
        ? edges((s) => s.policyConnect[0], 0)
        : edges((s) => s.line, 0).map((y) => y - LINE - 8),
      edges((s) => s.policyConnect[1], height),
    );
    const placed = placeNotes(
      notes(within !== undefined),
      edges((s) => s.policyConnect[1], height),
      slot,
      -4,
      MISSING_QUARTER - first,
    );

    // The quarter the election was called in, said under the dip it makes in the grey base.
    const dip = register.election.at;
    const called = `${formatQuarter(dip.quarter)}: general election called`;
    const reach = quarters.slice(
      dip.quarter - first,
      dip.quarter - first + Math.ceil((textWidth(called) + 3) / slot),
    );
    const marked =
      show === "rows" &&
      x(dip) + 3 + textWidth(called) <= width &&
      reach.every((q) => !q.missing && q.others >= dip.others);

    // The grey band's name: as rows, left of the election's words; as shares, clear of the notes
    // and after the long list arrives, where it cannot be read as the start of the note on that.
    const base = ["all other firms", "other firms"]
      .map((text): Label[] => {
        const at =
          show === "rows"
            ? placeInside(
                text,
                slot,
                edges((s) => s.line, 0).map((y) => y - LINE - 8),
                edges((s) => s.others[1], height),
                0,
                marked ? dip.quarter - first : quarters.length,
              )
            : placeInside(
                text,
                slot,
                quarters.map((q, i) => (q.missing ? 0 : (placed.roof[i] ?? 0))),
                quarters.map(() => 0),
                register.arrival.at.quarter - first,
              );
        return at === undefined ? [] : [{ text, x: at[0], y: at[1], anchor: "middle" }];
      })
      .find((found) => found.length > 0);

    return {
      slot,
      bands: { policyConnect: band((s) => s.policyConnect), others: band((s) => s.others) },
      line: runs.map((run) => edge(run, (s) => s.line, false)).join(""),
      grid: yTicks.filter((t) => t > 0).map((t) => ys(t)),
      notes: placed.placed,
      labels: [
        ...figures,
        ...[lineName(width, height)].filter((label) => label !== undefined),
        ...(within === undefined
          ? []
          : [{ text: NAME, x: within[0], y: within[1], anchor: "middle" } satisfies Label]),
        ...(base ?? []),
        ...(marked
          ? [
              {
                text: called,
                x: x(dip) + 3,
                y: ys(dip.others) + LINE,
                anchor: "start",
              } satisfies Label,
            ]
          : []),
      ],
      gap: {
        x: (MISSING_QUARTER - first) * slot,
        inside: slot >= 16 && height >= textWidth(UNPUBLISHED) + 16,
      },
    };
  }

  // The unpublished quarter is named inside its slot where that is wide enough to hold a line of
  // text, and under the axis where not: the room for that is the chart's, so it is settled here.
  let box = $state(0);
  const LEFT = 40;
  const RIGHT = 6;
  const roomy = $derived((box - LEFT - RIGHT) / Math.max(1, quarters.length) >= 16);
  const padding = $derived({ left: LEFT, right: RIGHT, top: 32, bottom: roomy ? 26 : 46 });
  /** The line is named by a key where its name does not fit on it. */
  const keyed = $derived(
    box > 0 && lineName(box - LEFT - RIGHT, HEIGHT - padding.top - padding.bottom) === undefined,
  );
</script>

{#if keyed}
  <Key
    mark="line"
    label="The line"
    items={[
      {
        label: LINE_NAME,
        colour: ON_FILL,
        gloss: "The most clients any firm but Policy Connect names for the quarter",
      },
    ]}
  />
{/if}

<div
  bind:clientWidth={box}
  class="font-chart"
  style:height="{HEIGHT}px"
  role="img"
  aria-label="Client rows per quarter, {formatQuarter(first)} to {formatQuarter(
    register.latest.quarter,
  )}, as {show === 'rows'
    ? 'counts'
    : 'shares of the quarter'}: Policy Connect's and all other firms'; the table view has every figure."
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
            format={show === "rows" ? formatCount : (v: number) => formatPercent(v, 0)}
            classes={{ tickLabel: "tick" }}
          />
          <!-- A year under its first quarter; every other year where the slots are narrow. -->
          <Axis
            placement="bottom"
            rule
            ticks={quarters
              .map((q) => q.quarter)
              .filter((q) => q % 4 === 0 && (at.slot >= 16 || Math.floor(q / 4) % 2 === 0))}
            format={(q: number) => String(Math.floor(q / 4))}
            classes={{ tickLabel: "tick" }}
          />
          <text x={-padding.left} y="-16" class="axis-title"
            >{show === "rows"
              ? "Client rows"
              : "Share of the quarter's client rows still shown"}</text
          >

          <!-- The quarter never published: an empty slot, named. -->
          <rect x={at.gap.x} y="0" width={at.slot} height={context.height} fill={ink.wash} />
          {#if at.gap.inside}
            <text
              transform="translate({at.gap.x + at.slot / 2 + 4},{context.height - 8}) rotate(-90)"
              class="tick">{UNPUBLISHED}</text
            >
          {:else}
            <line
              x1={at.gap.x + at.slot / 2}
              x2={at.gap.x + at.slot / 2}
              y1={context.height + 4}
              y2={context.height + 27}
              stroke={ink.axis}
            />
            <text
              x={Math.min(context.width - textWidth(UNPUBLISHED) / 2, at.gap.x + at.slot / 2)}
              y={context.height + 40}
              text-anchor="middle"
              class="tick">{UNPUBLISHED}</text
            >
          {/if}

          <path d={at.bands.others} fill={OTHERS} shape-rendering="crispEdges" />
          <path d={at.bands.policyConnect} fill={ACCENT} shape-rendering="crispEdges" />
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
          <path
            d={at.line}
            fill="none"
            stroke={ON_FILL}
            stroke-width="1.5"
            stroke-linejoin="round"
          />

          {#if hovered !== undefined && !hovered.missing}
            {@const x = (hovered.quarter - first + 0.5) * at.slot}
            <g pointer-events="none">
              <line
                x1={x}
                x2={x}
                y1="0"
                y2={context.height}
                stroke={ink.surface}
                stroke-width="3"
              />
              <line x1={x} x2={x} y1="0" y2={context.height} stroke={ink.primary} />
            </g>
          {/if}

          {#each at.labels as label (`${label.anchor}:${label.text}`)}
            <text
              x={label.x}
              y={label.y}
              text-anchor={label.anchor}
              class="mark-label"
              fill={ON_FILL}>{label.text}</text
            >
          {/each}
          <!-- As rows the notes stand on the figure's ground above the bands; as shares, on the grey,
             which they take with them where they cross the unpublished quarter. -->
          {#each at.notes as note (note.lines.join(" "))}
            {@const [colour, ground] =
              show === "rows" ? [ink.primary, ink.surface] : [ON_FILL, OTHERS]}
            {#if note.leader.to - note.leader.from >= 5}
              <line
                x1={note.leader.x}
                x2={note.leader.x}
                y1={note.leader.from}
                y2={note.leader.to}
                stroke={colour}
                stroke-opacity="0.7"
              />
            {/if}
            <text
              x={note.x}
              y={note.y}
              text-anchor={note.anchor}
              class="mark-label"
              fill={colour}
              stroke={ground}
              stroke-width="4"
              stroke-linejoin="round"
              paint-order="stroke"
            >
              {#each note.lines as line, i (line)}
                <tspan x={note.x} dy={i === 0 ? 0 : LINE}>{line}</tspan>
              {/each}
            </text>
          {/each}
        {/if}
      </Svg>
      <Tooltip.Root classes={ROOT}>
        {#snippet children({ data }: { data: Quarter })}
          <p class="text-[13px] font-semibold">
            {formatQuarter(data.quarter)}
            <span class="font-normal text-secondary">{formatQuarterMonths(data.quarter)}</span>
          </p>
          {#if data.missing}
            <p class="max-w-52 whitespace-normal text-secondary">
              Not published: no profile shows this quarter, though returns were due.
            </p>
          {:else}
            <table class="mt-1 w-full tabular-nums">
              <tbody>
                <tr>
                  <td class="pr-3">
                    <span
                      class="mr-1 inline-block size-2.5 rounded-[2px]"
                      style:background-color={ACCENT}
                    ></span>{NAME}
                  </td>
                  <td class="pr-2 text-right">{formatCount(data.policyConnect)}</td>
                  <td class="text-right text-secondary">{formatPercent(data.share)}</td>
                </tr>
                <tr>
                  <td class="pr-3">
                    <span
                      class="mr-1 inline-block size-2.5 rounded-[2px]"
                      style:background-color={OTHERS}
                    ></span>All other firms
                  </td>
                  <td class="pr-2 text-right">{formatCount(data.others)}</td>
                  <td class="text-right text-secondary">{formatPercent(1 - data.share)}</td>
                </tr>
                <tr class="border-t border-hairline font-semibold">
                  <td class="pt-0.5 pr-3">Client rows</td>
                  <td class="pt-0.5 pr-2 text-right">{formatCount(data.total)}</td>
                  <td></td>
                </tr>
              </tbody>
            </table>
            <p class="mt-1 max-w-64 whitespace-normal text-secondary">
              {plural(data.firms, "other firm")} named a client. The largest list of any, under today's
              name: {formatCount(data.largest)} ({formatPercent(data.largestShare)}), {data.largestFirms}.
            </p>
          {/if}
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
