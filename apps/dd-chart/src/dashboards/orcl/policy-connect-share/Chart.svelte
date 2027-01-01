<script lang="ts">
  // Two stepped bands, a quarter a step, so a list that appears in one quarter is a cliff and not a
  // slope. Policy Connect is the base, so its list is read from zero; every other firm's
  // declarations stand on it. LayerChart lays out, draws the axes and finds the quarter under the
  // pointer; the bands and the words are plain SVG on scales of the chart's own size.
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import ArrowKeys from "../ArrowKeys.svelte";
  import {
    COLOUR,
    ELECTIONS,
    MISSING_QUARTER,
    MISSING_QUARTER_LABEL,
    POLICY_CONNECT,
    quarterYear,
  } from "../data";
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
  import TipRows, { type TipText } from "../TipRows.svelte";
  import type { Quarter, Show } from "./load";

  let { quarters, show }: { quarters: readonly Quarter[]; show: Show } = $props();

  const BANDS = {
    policyConnect: { label: "Policy Connect", colour: COLOUR.policyConnect },
    others: { label: "All other firms", colour: COLOUR.named },
  } as const;
  /** The words on the last quarter stand in the right padding. */
  const PADDING = { left: 40, right: 68, top: 42, bottom: 26 };

  const first = $derived(quarters[0]?.quarter ?? 0);
  const latest = $derived(quarters.at(-1));
  const counts = $derived(show === "declarations");
  /** The top of each band, in the units of the y axis. */
  const own = $derived((q: Quarter): number => (counts ? q.policyConnect : q.share));
  const all = $derived((q: Quarter): number => (counts ? q.total : 1));
  const y = $derived(
    scaleLinear()
      .domain([0, Math.max(...quarters.map(all))])
      .nice(4),
  );

  /** What stands above the bands of a quarter; as shares they fill the plot and leave no room. */
  const notes = $derived(
    quarters.flatMap((q, i) => {
      if (show === "share") return [];
      if (q.quarter === POLICY_CONNECT.from) {
        const before = quarters[i - 1]?.policyConnect ?? 0;
        return [
          { q, i, text: `from ${formatCount(before)} to ${formatCount(q.policyConnect)} names` },
        ];
      }
      return q.quarter === ELECTIONS.days.at(-1)?.campaign
        ? [{ q, i, text: "election quarter" }]
        : [];
    }),
  );

  const tip = (q: Quarter): TipText => ({
    title: q.missing ? MISSING_QUARTER_LABEL : formatQuarter(q.quarter),
    rows: q.missing
      ? []
      : [
          { ...BANDS.policyConnect, value: q.nil ? "nil return" : formatCount(q.policyConnect) },
          { ...BANDS.others, value: formatCount(q.total - q.policyConnect) },
          { label: "Total", value: formatCount(q.total) },
          { label: "Policy Connect's share", value: formatPercent(q.share) },
        ],
  });
</script>

<div class="font-chart space-y-2">
  <Key label="Whose declarations" items={[BANDS.policyConnect, BANDS.others]} />
  <div class="h-[332px]">
    <Chart
      data={[...quarters]}
      x="quarter"
      xScale={scaleBand<number>()}
      y={all}
      yDomain={y.domain()}
      padding={PADDING}
      tooltipContext={{ mode: "band" }}
    >
      {#snippet children({ context })}
        {@const { width, height } = context}
        {@const slot = width / quarters.length}
        {@const ys = y.copy().range([height, 0])}
        {@const hovered = quarters.find((q) => q === context.tooltip.data)}
        <Svg aria-hidden="true">
          {#each quarters.filter((q) => !q.missing) as q (q.quarter)}
            {@const box = { x: (q.quarter - first) * slot, width: slot }}
            <g shape-rendering="crispEdges">
              <rect
                {...box}
                y={ys(all(q))}
                height={ys(own(q)) - ys(all(q))}
                fill={BANDS.others.colour}
              />
              <rect
                {...box}
                y={ys(own(q))}
                height={height - ys(own(q))}
                fill={BANDS.policyConnect.colour}
              />
            </g>
          {/each}
          <Axis
            placement="left"
            grid
            tickMarks={false}
            ticks={y.ticks(4)}
            format={counts ? formatCount : (v: number) => formatPercentWhole(v)}
            classes={{ tickLabel: "tick" }}
          />
          <!--
            A tick where each year begins, at the left edge of its first quarter, and the year beside
            it; fewer where the slots are narrow. The axis takes a scale of its own for that: the
            chart's band scale would put a tick mid-quarter.
          -->
          {@const every = slot >= 9 ? 1 : slot >= 4.4 ? 2 : 4}
          <Axis
            placement="bottom"
            rule
            scale={scaleLinear()
              .domain([first, first + quarters.length])
              .range([0, width])}
            ticks={quarters.map((q) => q.quarter).filter((q) => q % (4 * every) === 0)}
            format={(q: number) => String(quarterYear(q))}
            tickLength={14}
            tickLabelProps={{ textAnchor: "start", dx: 4, dy: 6 }}
            classes={{ tickLabel: "tick" }}
          />
          <text x={-PADDING.left} y="-26" class="axis-title">
            {counts ? "Client declarations" : "Share of the quarter's declarations"}
          </text>
          <!-- Its label runs left, as the note on the last election stands to the right. -->
          <MissingQuarter
            x={(MISSING_QUARTER - first) * slot}
            width={slot}
            {height}
            labelX={(MISSING_QUARTER - first + 1) * slot}
            anchor="end"
          />

          {#if hovered !== undefined && !hovered.missing}
            <rect
              x={(hovered.quarter - first) * slot}
              y={ys(all(hovered))}
              width={slot}
              height={height - ys(all(hovered))}
              fill="none"
              stroke={ink.primary}
              pointer-events="none"
            />
          {/if}

          {#each notes as { q, i, text } (i)}
            {@const x = i * slot + 4}
            <!-- Clear of the highest quarter it passes over. -->
            {@const under = quarters.slice(i, Math.ceil((x + textWidth(text)) / slot))}
            <Annotation
              {x}
              y={ys(Math.max(...under.map(all))) - 26}
              text={[`${formatQuarter(q.quarter)}:`, text]}
              to={{ x: (i + 0.5) * slot, y: ys(all(q)) }}
            />
          {/each}
          {#if latest !== undefined}
            <Annotation
              x={width + 12}
              y={height - 34}
              text={[
                `${formatQuarter(latest.quarter)}:`,
                `${formatCount(latest.policyConnect)} names,`,
                formatPercentWhole(latest.share),
              ]}
              to={{ x: width - 2, y: ys(own(latest) / 2) }}
            />
          {/if}
        </Svg>
        <Tooltip.Root classes={ROOT}>
          {#snippet children({ data }: { data: Quarter })}
            <TipRows {...tip(data)} />
          {/snippet}
        </Tooltip.Root>
        <ArrowKeys
          label="Client declarations by quarter in two stacked bands: Policy Connect's at the base, all other firms' above. Left and right arrows move between quarters; the table view has every figure."
          lines={[quarters]}
          at={context.tooltip.data ?? undefined}
          choose={(data: Quarter | undefined) => {
            if (data === undefined) context.tooltip.hide();
            else context.tooltip.show({ data });
          }}
          {tip}
        />
      {/snippet}
    </Chart>
  </div>
</div>
