<script lang="ts">
  // Two step curves over quarters since a firm first named a client: the share of runs (or of pairs)
  // that go on that long, for every firm but Policy Connect and for Policy Connect. LayerChart lays
  // the chart out, draws the axes and finds the quarter under the pointer; the steps and every
  // label are plain SVG on scales of the chart's own size.
  import { scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink, palette } from "../../../palette";
  import { formatCount, formatPercent, formatQuarter, formatShare, textWidth } from "../format";
  import { OTHERS } from "../neutral";
  import { ROOT } from "../Tip.svelte";
  import {
    FIRMS,
    HORIZON,
    LOOK_AHEAD,
    MEASURES,
    shareAt,
    type Firms,
    type Measure,
    type Point,
    type Survival,
  } from "./load";

  let { survival, measure }: { survival: Survival; measure: Measure } = $props();

  /** The line the title is about is twice the weight of the context line, whatever their lightness. */
  const LINE: Readonly<Record<Firms, { readonly colour: string; readonly width: number }>> = {
    others: { colour: palette.categorical[0], width: 3 },
    policyConnect: { colour: OTHERS, width: 1.5 },
  };
  /** Drawn in this order, so the line the title is about lies on top. */
  const ORDER: readonly Firms[] = ["policyConnect", "others"];
  /** The quarters whose value the main line states beside it, and those the axis names in years. */
  const STATED: readonly number[] = [1, 4, 8];
  /** A step is a quarter wide, the last like the rest: the x domain ends a quarter past the horizon. */
  const xDomain: [number, number] = [0, HORIZON + 1];
  const yDomain: [number, number] = [0, 1];
  const xTicks = Array.from({ length: HORIZON / 4 + 1 }, (_, i) => i * 4);
  const yTicks = [0, 0.25, 0.5, 0.75, 1];
  const padding = { left: 40, right: 46, top: 30, bottom: 62 };

  const words = $derived(MEASURES[measure]);
  const points = $derived(survival.curves[measure]);
  const at = (firms: Firms, quartersOn: number): number => shareAt(points, firms, quartersOn);
  const pairsBy = $derived(formatQuarter(survival.pairsBy));
  /** Which pairs the first-to-last count takes, and why not all: said under the controls, with what a pair is. */
  const counted = $derived(
    measure === "first_to_last"
      ? ` Counted: the ${formatCount(
          (points[0]?.others.seen ?? 0) + (points[0]?.policyConnect.seen ?? 0),
        )} pairs first named by ${pairsBy}, so that each has at least ${String(LOOK_AHEAD / 4)} years of returns after any quarter shown in which to be named again.`
      : "",
  );
  const drop = $derived(`${formatPercent(1 - at("others", 1), 0)} ${words.gone}`);
  /**
   * What neither count is, with the share of the main line's firms' pairs that came back: of the same
   * pairs the first-to-last count takes, since a pair first named lately has had little time to.
   */
  const note = $derived(
    `${words.not}: ${formatShare(survival.resumed, survival.pairs)} of all other firms’ pairs first named by ${pairsBy} have stopped and resumed`,
  );
  /** Both stand in the plot where a line of each fits beside the curves, else above the chart. */
  let width = $state(0);
  const plot = $derived(Math.max(0, width - padding.left - padding.right));
  const dropInside = $derived(plot / (HORIZON + 1) + 7 + textWidth(drop) <= plot);
  const noteInside = $derived(textWidth(note) <= plot * (1 - 2 / HORIZON));
  const when = (quartersOn: number): string =>
    quartersOn === 0
      ? "The first quarter"
      : `${String(quartersOn)} quarter${quartersOn === 1 ? "" : "s"} on${
          quartersOn % 4 === 0
            ? ` (${String(quartersOn / 4)} year${quartersOn === 4 ? "" : "s"})`
            : ""
        }`;
</script>

<p class="font-chart text-xs text-secondary">
  {words.means}{counted}
  {#if !dropInside}
    {drop}.
  {/if}
  {#if !noteInside}
    {note.charAt(0).toUpperCase()}{note.slice(1)}.
  {/if}
</p>

<div
  bind:clientWidth={width}
  class="font-chart h-[360px]"
  role="img"
  aria-label="Two step curves of the share of {words.units} that go on, by quarters since the firm first named the client, 0 to {HORIZON}: {FIRMS
    .others.label} fall to {formatPercent(at('others', 1), 0)} after one quarter and {formatPercent(
    at('others', HORIZON),
  )} after {HORIZON}, {FIRMS.policyConnect.label} to {formatPercent(
    at('policyConnect', 1),
    0,
  )} and {formatPercent(at('policyConnect', HORIZON))}; the table view has every count."
>
  <Chart
    data={[...points]}
    x={(p: Point) => p.quartersOn + 0.5}
    y={(p: Point) => p.others.share}
    {xDomain}
    {yDomain}
    {padding}
    tooltipContext={{ mode: "bisect-x" }}
  >
    {#snippet children({ context })}
      {@const xs = scaleLinear().domain(xDomain).range([0, context.width])}
      {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
      {@const step = xs(1) - xs(0)}
      <!-- The chart's x is the middle of a step, so the nearest point is the step under the pointer. -->
      {@const hovered = points.find((p) => p === context.tooltip.data)}
      <!-- A step holds its share for its quarter, the last one too: no return falls between two quarters. -->
      {@const path = (firms: Firms) =>
        `${points
          .map((p, i) =>
            i === 0
              ? `M${xs(p.quartersOn).toFixed(1)},${ys(p[firms].share).toFixed(1)}`
              : `H${xs(p.quartersOn).toFixed(1)}V${ys(p[firms].share).toFixed(1)}`,
          )
          .join("")}H${context.width.toFixed(1)}`}
      <!-- A line's name stands above it at the right: over the step its left end is in, the highest it spans. -->
      {@const above = (firms: Firms, text: string) =>
        ys(at(firms, xs.invert(context.width - textWidth(text)))) - 8}
      {@const dropX = xs(1) + 7}
      {@const beside =
        !dropInside || dropX + textWidth(drop) + 28 + textWidth(note) <= context.width}
      <!-- Policy Connect's gloss goes where name and gloss would take most of the plot's width. -->
      {@const glossed =
        textWidth(`${FIRMS.policyConnect.label}: ${FIRMS.policyConnect.gloss}`) <=
        context.width * 0.6}
      {@const policyConnect = glossed
        ? `${FIRMS.policyConnect.label}: ${FIRMS.policyConnect.gloss}`
        : FIRMS.policyConnect.label}
      <!-- Every year is named where the names fit side by side; a narrower plot keeps the ends. -->
      {@const yearGap = step * 4 - textWidth(`${String(HORIZON / 4)} years`)}
      {@const years =
        yearGap >= 12 ? xTicks.slice(1) : yearGap >= 6 ? [4, 8, HORIZON] : [4, HORIZON]}
      <Svg>
        <Axis
          placement="left"
          grid
          tickMarks={false}
          ticks={yTicks}
          format={(t: number) => formatPercent(t, 0)}
          classes={{ tickLabel: "tick" }}
        />
        <Axis
          placement="bottom"
          rule
          ticks={xTicks}
          format={(t: number) => String(t)}
          classes={{ tickLabel: "tick" }}
        />
        {#each years as t (t)}
          <text x={xs(t)} y={context.height + 34} text-anchor="middle" class="tick"
            >{t / 4} year{t === 4 ? "" : "s"}</text
          >
        {/each}
        <text x={-padding.left} y="-14" class="axis-title">{words.yTitle}</text>
        <text x={context.width / 2} y={context.height + 56} text-anchor="middle" class="axis-title"
          >Quarters since first named</text
        >

        {#if hovered}
          <rect
            x={xs(hovered.quartersOn)}
            width={step}
            y={0}
            height={context.height}
            fill={ink.primary}
            fill-opacity="0.08"
            pointer-events="none"
          />
        {/if}
        {#each ORDER as firms (firms)}
          <path
            d={path(firms)}
            fill="none"
            stroke={LINE[firms].colour}
            stroke-width={LINE[firms].width}
            stroke-linejoin="round"
          />
          <text
            x={context.width + 7}
            y={ys(at(firms, HORIZON))}
            dy="0.32em"
            class="mark-label"
            font-weight={firms === "others" ? 600 : 400}
            fill={ink.primary}>{formatPercent(at(firms, HORIZON))}</text
          >
        {/each}
        <text
          x={context.width}
          y={above("policyConnect", policyConnect)}
          text-anchor="end"
          class="mark-label"
          fill={ink.primary}
          >{FIRMS.policyConnect.label}{#if glossed}:
            <tspan fill={ink.secondary}>{FIRMS.policyConnect.gloss}</tspan>{/if}</text
        >
        <text
          x={context.width}
          y={above("others", FIRMS.others.label)}
          text-anchor="end"
          class="mark-label"
          font-weight="600"
          fill={ink.primary}>{FIRMS.others.label}</text
        >

        <!-- The main line's value where a reader looks for it: one quarter, one year, two years on. -->
        {#each STATED as quartersOn (quartersOn)}
          {@const cx = xs(quartersOn)}
          {@const cy = ys(at("others", quartersOn))}
          <circle {cx} {cy} r="3.5" fill={LINE.others.colour} />
          <text x={cx + 6} y={cy - 7} class="mark-label" font-weight="600" fill={ink.primary}
            >{formatPercent(at("others", quartersOn), 0)}</text
          >
        {/each}

        <!-- The first drop, named at its top, clear of both lines; and what a run is not. -->
        {#if dropInside}
          <text x={dropX} y="13" class="mark-label" fill={ink.primary}>{drop}</text>
        {/if}
        {#if noteInside}
          <text
            x={context.width}
            y={beside ? 13 : 30}
            text-anchor="end"
            class="mark-label"
            fill={ink.secondary}>{note}</text
          >
        {/if}

        <!-- The step under the pointer is shaded; each line's dot stands where that step begins. -->
        {#if hovered}
          {#each ORDER as firms (firms)}
            <circle
              cx={xs(hovered.quartersOn)}
              cy={ys(hovered[firms].share)}
              r="4"
              fill={LINE[firms].colour}
              stroke={ink.surface}
              pointer-events="none"
            />
          {/each}
        {/if}
      </Svg>
      <!-- Beside the shaded step, and under the row of notes at the top of the plot. -->
      <Tooltip.Root x="data" xOffset={step / 2 + 10} y={padding.top + 24} classes={ROOT}>
        {#snippet children({ data }: { data: Point })}
          <p class="text-[13px] font-semibold">{when(data.quartersOn)}</p>
          <table class="mt-1 w-full tabular-nums">
            <tbody>
              {#each ORDER.toReversed() as firms (firms)}
                <tr>
                  <td class="pr-3">
                    <span
                      class="mr-1 inline-block h-0.5 w-3.5 align-middle"
                      style:background-color={LINE[firms].colour}
                    ></span>{FIRMS[firms].label}
                  </td>
                  <td class="pr-3 text-right font-semibold">{formatPercent(data[firms].share)}</td>
                  <td class="text-right text-secondary"
                    >{formatCount(data[firms].running)} of {formatCount(data[firms].seen)}</td
                  >
                </tr>
              {/each}
            </tbody>
          </table>
          <p class="mt-1 max-w-64 whitespace-normal text-secondary">
            {#if data.quartersOn === 0}
              Every {words.unit}, in the quarter the firm first names the client.
            {:else if measure === "runs"}
              Share {words.still}, of the {words.units} that began early enough to be seen that long.
            {:else}
              Share {words.still}, of the {words.units} first named by {pairsBy}.
            {/if}
          </p>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
