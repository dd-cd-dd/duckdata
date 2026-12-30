<script lang="ts">
  // The page's time series: two lines over twelve 31 Marches. The Registrar's count is the
  // reference, thin, in ink, a dot at each of its twelve readings; the firms the data still shows
  // are the subject, thick, in the page's blue. The band between them is what the data has lost,
  // and it closes at the dashed rule, the first ceasing day on record. LayerChart lays out, draws
  // the axes and finds the year under the pointer; the marks are plain SVG, their labels placed
  // from the lines themselves so that they clear them at any width.
  import { scaleLinear, type ScaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import { COLOUR, tint } from "../data";
  import { formatCount, formatDay, formatPercent, formatPercentWhole, textWidth } from "../format";
  import Key from "../Key.svelte";
  import { ROOT } from "../Tip.svelte";
  import TipRows, { type TipRow } from "../TipRows.svelte";
  import type { Register, Year } from "./load";

  let { register }: { register: Register } = $props();

  type Scale = ScaleLinear<number, number>;
  /** The two lines: `label` at a line's right end, `short` in the key that stands in for it. */
  const COUNT = {
    label: "The Registrar's count",
    short: "Registrar's count",
    colour: COLOUR.reference,
    width: 1.5,
  } as const;
  const SHOWN = {
    label: "Firms the data still shows",
    short: "Data still shows",
    colour: COLOUR.named,
    width: 3,
  } as const;
  /** The radius of a reading of the count, and the room an annotation leaves over a line. */
  const DOT = 3;
  const CLEAR = 10;
  const LEADING = 14;
  /** The least depth of the band, in px, that holds one line of text clear of both lines. */
  const ROOM = 20;

  const years = $derived(register.years);
  const first = $derived(years[0]);
  const last = $derived(register.last);
  /** The two years whose gap is spelt out: the widest, and the last before the lines meet. */
  const widest = $derived(register.widest);
  const lastShort = $derived(register.lastShort);
  const short = $derived(years.filter((y) => y.missing > 0));
  const earliest = $derived(register.ceasing.earliest);

  let width = $state(0);
  const narrow = $derived(width > 0 && width < 640);
  /** The names at the lines' right ends, the higher line's first; in a key above a narrow chart. */
  const ends = $derived(
    [
      { ...COUNT, value: last.count },
      { ...SHOWN, value: last.shown },
    ].toSorted((a, b) => b.value - a.value),
  );
  const padding = $derived({
    left: 36,
    right: narrow
      ? 16
      : 36 +
        Math.ceil(Math.max(...ends.map((e) => textWidth(`${e.label} ${formatCount(e.value)}`)))),
    top: 30,
    bottom: 28,
  });
  /** The chart in words: the counts exist only at the 31 Marches, so it speaks of those. */
  const spoken = $derived(
    [
      `Two lines of firms on the register at each 31 March, ${String(first.year)} to ${String(last.year)}: the Registrar's count, ${formatCount(first.count)} rising to ${formatCount(last.count)}, and the firms the data still shows as registered that day, ${formatCount(first.shown)} rising to ${formatCount(last.shown)}.`,
      ...(short.length > 0
        ? [
            `The data falls short of the count by up to ${formatCount(widest.missing)}, in ${String(widest.year)}, and by something at every 31 March from ${String(short[0]?.year ?? first.year)} to ${String(short.at(-1)?.year ?? first.year)}.`,
          ]
        : []),
      `The earliest ceasing day on record is ${formatDay(earliest)}.`,
      "The table view has every count.",
    ].join(" "),
  );

  const xDomain = $derived<[number, number]>([first.day - 75, last.day + 30]);
  const peak = $derived(Math.max(...years.map((y) => Math.max(y.count, y.shown))));
  const yTicks = $derived(scaleLinear().domain([0, peak]).ticks(5));
  const yDomain = $derived<[number, number]>([0, Math.ceil((peak + 5) / 20) * 20]);

  /** Either count on any day, along its line. */
  const along = (pick: (y: Year) => number): Scale =>
    scaleLinear()
      .domain(years.map((y) => y.day))
      .range(years.map(pick))
      .clamp(true);
  const countAt = $derived(along((y) => y.count));
  const shownAt = $derived(along((y) => y.shown));
  /** The band's two edges, with a point where the lines cross: it ends there, as the shortfall does. */
  const edges = $derived(
    years.flatMap((y, i): { day: number; top: number; floor: number }[] => {
      const next = years[i + 1];
      const here = { day: y.day, top: y.count, floor: Math.min(y.count, y.shown) };
      if (next === undefined || y.missing * next.missing >= 0) return [here];
      const t = y.missing / (y.missing - next.missing);
      const meet = y.count + t * (next.count - y.count);
      return [here, { day: y.day + t * (next.day - y.day), top: meet, floor: meet }];
    }),
  );

  const path = (xs: Scale, ys: Scale, pick: (y: Year) => number): string =>
    years
      .map((y, i) => `${i === 0 ? "M" : "L"}${xs(y.day).toFixed(1)},${ys(pick(y)).toFixed(1)}`)
      .join("");
  const band = (xs: Scale, ys: Scale): string =>
    `${edges.map((e, i) => `${i === 0 ? "M" : "L"}${xs(e.day).toFixed(1)},${ys(e.top).toFixed(1)}`).join("")}${edges
      .toReversed()
      .map((e) => `L${xs(e.day).toFixed(1)},${ys(e.floor).toFixed(1)}`)
      .join("")}Z`;

  /** The days under text that runs from `from` to `to` px: enough of them to find a line's turns. */
  const under = (xs: Scale, from: number, to: number): number[] =>
    Array.from({ length: 17 }, (_, i) => xs.invert(from + ((to - from) * i) / 16));
  /** The lowest baseline at which text from `from` to `to` px stands clear above the count's line. */
  const clearAbove = (xs: Scale, ys: Scale, from: number, to: number): number =>
    Math.min(...under(xs, from, to).map((day) => ys(countAt(day)))) - CLEAR;
  /**
   * The baseline at which one line of text from `from` to `to` px sits midway in the band, under
   * the count's line and over the data's, where the band is deep enough to hold it.
   */
  const clearWithin = (xs: Scale, ys: Scale, from: number, to: number): number | undefined => {
    const days = under(xs, from, to);
    const top = Math.max(...days.map((day) => ys(countAt(day))));
    const floor = Math.min(...days.map((day) => ys(shownAt(day))));
    return floor - top >= ROOM ? (top + floor) / 2 + 4 : undefined;
  };
  const widthOf = (lines: readonly string[]): number => Math.max(...lines.map(textWidth));
  /**
   * Where the widest gap's phrase starts. In the band it speaks of, beside its bracket, where one
   * line fits there; over the count's line where the chart is narrow or the band too thin.
   */
  const widestAt = (xs: Scale, ys: Scale): { x: number; y: number } => {
    const beside = xs(widest.day) + 8;
    const within =
      widestLines.length > 1
        ? undefined
        : clearWithin(xs, ys, beside - 4, beside + widthOf(widestLines) + 4);
    if (within !== undefined) return { x: beside, y: within };
    const x = Math.max(0, xs(widest.day) - 5);
    return {
      x,
      y:
        clearAbove(xs, ys, x - 4, x + widthOf(widestLines) + 6) -
        (widestLines.length - 1) * LEADING,
    };
  };

  /**
   * The three annotations, and no more: the widest gap, the last one, and the day the rule marks.
   * A narrow chart breaks the first and the third where the phrase does.
   */
  const widestLines = $derived.by(() => {
    const share = formatPercentWhole(widest.missing / widest.count);
    return narrow
      ? [`${formatCount(widest.missing)} firms`, `short, ${share}`]
      : [`${formatCount(widest.missing)} firms short, ${share}`];
  });
  const lastShortText = $derived(
    lastShort &&
      `${formatCount(lastShort.missing)} short, ${formatPercentWhole(lastShort.missing / lastShort.count)}`,
  );
  const ruleLines = $derived(
    narrow
      ? [`${formatDay(earliest)}: first`, "leaving day on record"]
      : [`${formatDay(earliest)}: first leaving day on record`],
  );

  /**
   * A year's tooltip: the two counts, what is missing where the data falls short, and a sentence
   * only where one is needed. Where the data shows more than the count, the sentence says so.
   */
  const tipRows = (y: Year): TipRow[] => [
    { label: COUNT.label, value: formatCount(y.count), colour: COUNT.colour },
    { label: "Firms the data shows", value: formatCount(y.shown), colour: SHOWN.colour },
    ...(y.missing < 0
      ? []
      : [
          {
            label: "Short of the count",
            value:
              y.missing > 0
                ? `${formatCount(y.missing)} · ${formatPercent(y.missing / y.count)}`
                : "none",
          },
        ]),
    ...(y.ownStatement
      ? []
      : [
          {
            label: `The count of ${formatCount(y.count)} is read from the ${y.statedIn} statement.`,
          },
        ]),
    ...(y.missing < 0
      ? [
          {
            label: `The data shows ${formatCount(-y.missing)} more than the count: a firm's registration and ceasing days are not always the days it was on the register.`,
          },
        ]
      : []),
  ];
</script>

<div class="font-chart space-y-2" bind:clientWidth={width}>
  {#if narrow}
    <Key
      items={ends.map((e) => ({
        label: `${e.short} ${formatCount(e.value)}`,
        colour: e.colour,
        gloss: e.label,
      }))}
      mark="line"
      label="The two counts, and each at {formatDay(last.day)}"
    />
  {/if}
  <div class={narrow ? "h-[340px]" : "h-[360px]"} role="img" aria-label={spoken}>
    <Chart
      data={[...years]}
      x="day"
      y="count"
      {xDomain}
      {yDomain}
      {padding}
      tooltipContext={{ mode: "bisect-x" }}
    >
      {#snippet children({ context })}
        {@const xs = scaleLinear().domain(xDomain).range([0, context.width])}
        {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
        {@const hovered = years.find((y) => y === context.tooltip.data)}
        {@const ruleX = xs(earliest)}
        {@const widestXY = widestAt(xs, ys)}
        {@const endsY = (ys(last.count) + ys(last.shown)) / 2}
        <Svg>
          <Axis
            placement="left"
            grid
            tickMarks={false}
            ticks={yTicks}
            format={formatCount}
            classes={{ tickLabel: "tick" }}
          />
          <!-- A tick at each 31 March, named by its year; every other one where they would touch. -->
          <Axis
            placement="bottom"
            rule
            ticks={years
              .filter((y) => context.width >= 420 || (last.year - y.year) % 2 === 0)
              .map((y) => y.day)}
            format={(day: number) => String(years.find((y) => y.day === day)?.year ?? "")}
            classes={{ tickLabel: "tick" }}
          />
          <text x={-padding.left} y="-14" class="axis-title">Firms on the register at 31 March</text
          >

          <!-- What the data has lost: the count less the firms it still shows. -->
          <path d={band(xs, ys)} fill={tint(COLOUR.context)} />
          <!-- The first ceasing day on record: a firm that left before it is gone from the data. -->
          <line
            x1={ruleX}
            x2={ruleX}
            y1="0"
            y2={context.height}
            stroke={ink.secondary}
            stroke-dasharray="3 3"
          />

          <!-- The year under the pointer: a rule under the lines, its two readings over them. -->
          {#if hovered}
            <line
              x1={xs(hovered.day)}
              x2={xs(hovered.day)}
              y1="0"
              y2={context.height}
              stroke={ink.primary}
              stroke-opacity="0.4"
              pointer-events="none"
            />
          {/if}

          <path
            d={path(xs, ys, (y) => y.shown)}
            fill="none"
            stroke={SHOWN.colour}
            stroke-width={SHOWN.width}
            stroke-linejoin="round"
            stroke-linecap="round"
          />
          <path
            d={path(xs, ys, (y) => y.count)}
            fill="none"
            stroke={COUNT.colour}
            stroke-width={COUNT.width}
            stroke-linejoin="round"
            stroke-linecap="round"
          />

          <!-- The two gaps spelt out: a bracket from the count down to the data's line. -->
          <Annotation
            x={widestXY.x}
            y={widestXY.y}
            text={widestLines}
            span={{
              x1: xs(widest.day),
              y1: ys(widest.count) + DOT + 2,
              x2: xs(widest.day),
              y2: ys(widest.shown),
            }}
          />
          {#if lastShort && lastShortText}
            {@const x = xs(lastShort.day) + 5}
            <Annotation
              {x}
              y={clearAbove(xs, ys, x - textWidth(lastShortText) - 4, x + 6)}
              text={lastShortText}
              anchor="end"
              span={{
                x1: xs(lastShort.day),
                y1: ys(lastShort.count) + DOT + 2,
                x2: xs(lastShort.day),
                y2: ys(lastShort.shown),
              }}
            />
          {/if}
          <Annotation
            x={ruleX - 7}
            y={context.height - 10 - (ruleLines.length - 1) * LEADING}
            text={ruleLines}
            anchor="end"
          />

          <!-- One dot for each reading of the count; hollow where a later statement gives it. -->
          {#each years as y (y.year)}
            <circle
              cx={xs(y.day)}
              cy={ys(y.count)}
              r={DOT}
              fill={y.ownStatement ? COUNT.colour : ink.hollow}
              stroke={COUNT.colour}
              stroke-width={COUNT.width}
            />
          {/each}

          {#each narrow ? [] : ends as end, i (end.label)}
            {@const y = endsY + (i - (ends.length - 1) / 2) * 18}
            <line
              x1={xs(last.day) + 10}
              x2={xs(last.day) + 24}
              y1={y}
              y2={y}
              stroke={end.colour}
              stroke-width={end.width}
              stroke-linecap="round"
            />
            <text x={xs(last.day) + 30} {y} dy="0.32em" class="mark-label" fill={ink.primary}
              >{end.label} <tspan class="font-semibold">{formatCount(end.value)}</tspan></text
            >
          {/each}

          {#if hovered}
            <circle
              cx={xs(hovered.day)}
              cy={ys(hovered.shown)}
              r="5"
              fill={SHOWN.colour}
              stroke={ink.primary}
              stroke-width="1"
              pointer-events="none"
            />
            <circle
              cx={xs(hovered.day)}
              cy={ys(hovered.count)}
              r={DOT + 1}
              fill={hovered.ownStatement ? COUNT.colour : ink.hollow}
              stroke={COUNT.colour}
              stroke-width={COUNT.width}
              pointer-events="none"
            />
          {/if}
        </Svg>
        <Tooltip.Root classes={ROOT}>
          {#snippet children({ data }: { data: Year })}
            <TipRows title={formatDay(data.day)} rows={tipRows(data)} />
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  </div>
</div>
