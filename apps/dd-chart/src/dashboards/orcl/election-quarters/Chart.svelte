<script lang="ts">
  // A bar a quarter, up or down from zero: the change in clients named against the quarter before.
  // LayerChart lays the chart out, draws the y axis and finds the bar under the pointer; the bars,
  // the years, the polling days and every label are plain SVG on scales of the chart's own size.
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR, MISSING_QUARTER_LABEL, quarterStart, quarterYear, toDate } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
    formatQuarter,
    formatQuarters,
    formatSigned,
    plural,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import MissingQuarter from "../MissingQuarter.svelte";
  import { ROOT } from "../Tip.svelte";
  import TipRows from "../TipRows.svelte";
  import type { Change, Changes } from "./load";

  let { model }: { model: Changes } = $props();

  const LINE = 14;
  let width = $state(0);
  /**
   * Under about 11 px a quarter: polling days on two lines, every other year named, and the notes
   * under the falls on two lines where they must be.
   */
  const tight = $derived(width < 580);

  /** The same band the chart is given, so the bars stand where its pointer expects them. */
  const band = () => scaleBand<number>().paddingInner(0.3).paddingOuter(0.4);
  /** A narrow chart writes the label of the unpublished quarter under the years, clear of the bars. */
  const padding = $derived({ left: 40, right: 4, top: tight ? 40 : 26, bottom: tight ? 42 : 24 });
  const lowest = $derived(Math.min(0, ...model.changes.map((c) => c.change)));
  const highest = $derived(Math.max(0, ...model.changes.map((c) => c.change)));
  /**
   * A gridline every 20 points within the data. The domain runs on past it: above for the label of
   * the tallest bar, below for the labels of the falls and the notes under them, which take a
   * second line where the chart is narrow.
   */
  const yDomain = $derived<[number, number]>([
    Math.floor((lowest - (tight ? 0.27 : 0.18)) * 20) / 20,
    Math.ceil(highest * 5 + 0.5) / 5,
  ]);
  const yTicks = $derived(
    Array.from({ length: 16 }, (_, i) => (i - 5) / 5).filter((t) => t >= lowest && t <= highest),
  );
  /** A change to one decimal, for the tooltip: "+85.9%", "−27.0%". */
  const signed = (fraction: number): string => `${formatSigned(fraction * 100, 1)}%`;

  /** The years on the axis, each with its first and last quarter among the slots. */
  const years = $derived(
    [...new Set(model.slots.map(quarterYear))].map((year) => {
      const own = model.slots.filter((q) => quarterYear(q) === year);
      return { year, first: own[0] ?? 0, last: own.at(-1) ?? 0 };
    }),
  );
  /** Where a day falls among the slots, as a quarter and the share of it gone by. */
  const dayAt = (day: number): { quarter: number; gone: number } => {
    const date = toDate(day);
    const quarter = date.getUTCFullYear() * 4 + Math.floor(date.getUTCMonth() / 3);
    const start = quarterStart(quarter);
    return { quarter, gone: (day - start) / (quarterStart(quarter + 1) - start) };
  };

  /** The bars of an election whose fall can only be measured from first returns: outlined. */
  const outlined = $derived(
    new Set(model.elections.flatMap((e) => (e.campaign.fromFirst ? [e.campaign, e.after] : []))),
  );
  /** The bars the title is about, each with its value written at its end. */
  const valued = $derived(
    model.elections.flatMap((e) => (e.campaign.fromFirst ? [] : [e.campaign, e.after])),
  );
  /** The largest fall with no election behind it: the counter-example, said on the chart. */
  const counter = $derived(
    model.changes
      .filter((c) => c.role === "other" && !c.fromFirst && c.change < 0)
      .toSorted((a, b) => a.change - b.change)[0],
  );
  const counterText = $derived(
    counter === undefined
      ? []
      : tight
        ? [
            `${formatQuarter(counter.quarter)}: ${formatPercentWhole(counter.change)},`,
            "no election",
          ]
        : [`${formatQuarter(counter.quarter)}: ${formatPercentWhole(counter.change)}, no election`],
  );
  const FROM_FIRST = "from first returns";
  /** The elections whose two bars are outlined, for the key: "2015". */
  const outlinedYears = $derived(
    model.elections.filter((e) => e.campaign.fromFirst).map((e) => quarterYear(e.campaign.quarter)),
  );

  /** What the tooltip says of a bar: what the quarter is to an election, and at most five rows. */
  const tip = (c: Change): { sub?: string; rows: { label: string; value: string }[] } => {
    const rows = [
      { label: "Change in clients named", value: signed(c.change) },
      {
        label: "Clients named, before and now",
        value: `${formatCount(c.before)} → ${formatCount(c.now)}`,
      },
      { label: "Firms compared", value: formatCount(c.firms) },
    ];
    const election = model.elections.find((e) => e.campaign === c || e.after === c);
    if (election === undefined) return { rows };
    /** Where the firms with a return in all three quarters ended: not always all the firms of the bar. */
    const level = {
      label: "Level after, of level before campaign",
      value: `${formatPercent(election.level.share)} (${plural(election.level.firms, "firm")})`,
    };
    return election.campaign === c
      ? {
          sub: `campaign quarter${c.fromFirst ? `, ${FROM_FIRST}` : ""}`,
          rows: [
            ...rows,
            {
              label: "Same quarter, other years",
              value: `${signed(election.season.low.change)} to ${signed(election.season.high.change)}`,
            },
            level,
          ],
        }
      : {
          sub: "quarter after the campaign",
          rows: [...rows, level],
        };
  };
</script>

<div class="font-chart space-y-3">
  <Key
    label="What a bar and a line are"
    items={[
      {
        label: "Election quarters",
        colour: COLOUR.named,
        gloss: `The quarter most of a general election campaign fell in, and the quarter after it${outlinedYears.map((year) => `. Outlined: the ${String(year)} election, whose fall can only be measured from first returns`).join("")}`,
      },
      { label: "Other quarters", colour: COLOUR.context },
      {
        label: "Seasonal range",
        colour: COLOUR.reference,
        mark: "line",
        gloss:
          "From the largest fall to the largest rise in the same calendar quarter of the other years; campaign quarters and the quarters after them left out",
      },
    ]}
  />
  <div>
    <p class="axis-title">Change in clients named on the quarter before</p>
    <div
      class={tight ? "h-[344px]" : "h-[310px]"}
      bind:clientWidth={width}
      role="img"
      aria-label="Bars of the change in clients named from one quarter to the next among the same firms, {formatQuarters(
        model.slots[0] ?? 0,
        model.slots.at(-1) ?? 0,
      )}, with the quarters of {formatCount(
        model.elections.length,
      )} general election campaigns and the quarters after them picked out; the table view has every figure."
    >
      <Chart
        data={[...model.changes]}
        x="quarter"
        xScale={band()}
        xDomain={[...model.slots]}
        y="change"
        {yDomain}
        {padding}
        tooltipContext={{ mode: "band" }}
      >
        {#snippet children({ context })}
          {@const xs = band()
            .domain([...model.slots])
            .range([0, context.width])}
          {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
          {@const bw = xs.bandwidth()}
          {@const gutter = xs.step() - bw}
          {@const left = (q: number): number => (xs(q) ?? 0) - gutter / 2}
          {@const hovered = model.changes.find((c) => c === context.tooltip.data)}
          {@const row = context.height - 6 - (counterText.length - 1) * LINE}
          {@const gapLabelY = tight ? context.height + 35 : 12}
          {@const gapEnd = left(model.gap.at(-1) ?? 0) + xs.step()}
          {@const gapLabelEnd = tight ? gapEnd : left(model.gap[0] ?? 0) - 6}
          <Svg>
            <Axis
              placement="left"
              grid
              tickMarks={false}
              ticks={yTicks}
              format={(v: number) => formatPercentWhole(v, true)}
              classes={{ tickLabel: "tick" }}
            />

            <!-- The years: a mark where each begins, its name under its quarters. -->
            {#each years as y (y.year)}
              {#if y.first !== model.slots[0]}
                <line
                  x1={left(y.first)}
                  x2={left(y.first)}
                  y1={context.height}
                  y2={context.height + 5}
                  stroke={ink.axis}
                />
              {/if}
              {#if !tight || y.year % 2 === 1}
                <text
                  x={(left(y.first) + left(y.last) + xs.step()) / 2}
                  y={context.height + 17}
                  text-anchor="middle"
                  class="tick">{y.year}</text
                >
              {/if}
            {/each}

            <!-- The slots with nothing to compare: the unpublished quarter and the one after it. -->
            {#if model.gap.length > 0}
              {@const from = left(model.gap[0] ?? 0)}
              <!-- The label ends at the hatch: beside it, or under the years where the chart is
                   narrow and a label in the plot would lie across another election's rule. -->
              <MissingQuarter
                x={from}
                width={gapEnd - from}
                height={context.height}
                labelX={gapLabelEnd}
                labelY={gapLabelY}
                anchor="end"
              />
              {#if !tight}
                <text
                  x={gapLabelEnd}
                  y={gapLabelY + LINE}
                  text-anchor="end"
                  class="mark-label"
                  fill={ink.secondary}
                  stroke={ink.surface}
                  stroke-width="3"
                  stroke-linejoin="round"
                  paint-order="stroke">no comparison</text
                >
              {/if}
            {/if}

            <!-- Polling days, each where it falls in its quarter: typed in, not read from the data.
                 The rule runs down to zero, and gives way to the label of the gap where it meets it. -->
            {#each model.elections as e (e.day)}
              {@const at = dayAt(e.day)}
              {@const x = left(at.quarter) + at.gone * xs.step()}
              {@const day = formatDay(e.day)}
              {@const meets =
                !tight &&
                model.gap.length > 0 &&
                x < gapLabelEnd + 4 &&
                x > gapLabelEnd - textWidth(MISSING_QUARTER_LABEL) - 4}
              <path
                d="M{x},-5V{meets
                  ? `${String(gapLabelY - 13)}M${String(x)},${String(gapLabelY + LINE + 6)}V`
                  : ''}{ys(0)}"
                fill="none"
                stroke={COLOUR.reference}
                stroke-dasharray="2 3"
              />
              {#each tight ? [day.slice(0, -5), day.slice(-4)] : [day] as line, i (i)}
                <text
                  {x}
                  y={(tight ? -24 : -10) + i * LINE}
                  text-anchor="middle"
                  class="mark-label"
                  fill={COLOUR.reference}>{line}</text
                >
              {/each}
            {/each}

            <!-- An election's bars measured from first returns are hollow: the same quarters, on thinner ground. -->
            {#each model.changes as c (c.quarter)}
              {@const hollow = outlined.has(c)}
              {@const inset = hollow ? 0.75 : 0}
              <rect
                x={(xs(c.quarter) ?? 0) + inset}
                y={ys(Math.max(0, c.change)) + inset}
                width={Math.max(0, bw - inset * 2)}
                height={Math.max(0, Math.abs(ys(c.change) - ys(0)) - inset * 2)}
                fill={hollow ? ink.hollow : c.role === "other" ? COLOUR.context : COLOUR.named}
                stroke={hollow ? COLOUR.named : "none"}
                stroke-width="1.5"
                opacity={hovered === undefined || hovered === c ? 1 : 0.45}
              />
            {/each}
            <line x1="0" x2={context.width} y1={ys(0)} y2={ys(0)} stroke={ink.axis} />

            <!-- Beside each campaign's bar, how far the same calendar quarter has moved in the other
                 years: capped where the gap between bars has room for caps, and where it has not a
                 bracket whose ends reach across the bar, so it cannot be taken for a day's rule. -->
            {#each model.elections as e (e.day)}
              {@const x = left(e.campaign.quarter)}
              {@const cap = Math.min(2.5, gutter / 2 - 0.75)}
              {@const [from, to] = cap < 2 ? [x, x + gutter / 2 + bw] : [x - cap, x + cap]}
              {@const [top, bottom] = [ys(e.season.high.change), ys(e.season.low.change)]}
              <path
                d="M{from},{top}H{to}M{x},{top}V{bottom}M{from},{bottom}H{to}"
                fill="none"
                stroke={COLOUR.reference}
                stroke-width={tight ? 1 : 1.5}
              />
            {/each}

            <!-- The six bars of the title: the value at the bar's end, from its left edge on, so a
                 fall's runs under the rise beside it and a rise's stands clear of the polling day. -->
            {#each valued as c (c.quarter)}
              <text
                x={(xs(c.quarter) ?? 0) + 1}
                y={c.change < 0 ? ys(c.change) + 13 : ys(c.change) - 5}
                class="mark-label font-semibold tabular-nums"
                fill={ink.primary}
                stroke={ink.surface}
                stroke-width="3"
                stroke-linejoin="round"
                paint-order="stroke">{formatPercentWhole(c.change, true)}</text
              >
            {/each}

            <!-- Two notes in a row under the falls, each led to its bar. -->
            {#each model.elections.filter((e) => e.campaign.fromFirst) as e (e.day)}
              {@const x = xs(e.campaign.quarter) ?? 0}
              <Annotation
                {x}
                y={row}
                text={FROM_FIRST}
                to={{ x: x + bw / 2, y: ys(Math.min(0, e.campaign.change)) }}
              />
            {/each}
            {#if counter !== undefined}
              {@const x = xs(counter.quarter) ?? 0}
              {@const taken = model.elections.some((e) => e.campaign.fromFirst)
                ? (xs(model.slots[0] ?? 0) ?? 0) + textWidth(FROM_FIRST) + 12
                : 0}
              <Annotation
                x={Math.max(taken, x + bw - Math.max(...counterText.map(textWidth)))}
                y={row}
                text={counterText}
                to={{ x: x + bw / 2, y: ys(counter.change) }}
              />
            {/if}
          </Svg>
          <Tooltip.Root classes={ROOT}>
            {#snippet children({ data }: { data: Change })}
              <TipRows title={formatQuarter(data.quarter)} {...tip(data)} />
            {/snippet}
          </Tooltip.Root>
        {/snippet}
      </Chart>
    </div>
  </div>
</div>
