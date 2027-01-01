<script lang="ts">
  // Two lines over the 31 Marches. The Registrar's count is the reference, thin, in ink, a dot at
  // each reading; the firms the data still shows are the subject, thick, in the page's blue. The
  // band between them is what the data has lost, and it closes at the dashed rule, the first
  // ceasing day on record.
  import { scaleLinear } from "d3-scale";
  import { Area, Axis, Chart, Spline, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import ArrowKeys from "../ArrowKeys.svelte";
  import { COLOUR, tint } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatPercentWhole,
    formatSigned,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import { ROOT } from "../Tip.svelte";
  import TipRows, { type TipText } from "../TipRows.svelte";
  import type { Register, Year } from "./load";

  let { register }: { register: Register } = $props();

  const COUNT = { label: "The Registrar's count", colour: COLOUR.reference, width: 1.5 } as const;
  const SHOWN = { label: "Firms the data still shows", colour: COLOUR.named, width: 3 } as const;
  /** The radius of a reading of the count. */
  const DOT = 3;

  const years = $derived(register.years);
  const last = $derived(register.last);
  /** The two years whose gap is spelt out: the widest, and the last before the lines meet. */
  const widest = $derived(register.widest);
  const lastShort = $derived(register.lastShort);
  const earliest = $derived(formatDay(register.ceasing.earliest));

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
      : 36 + Math.max(...ends.map((e) => textWidth(`${e.label} ${formatCount(e.value)}`))),
    top: 30,
    bottom: 28,
  });
  const xDomain = $derived<[number, number]>([
    Math.min(...years.map((y) => y.day)) - 75,
    last.day + 30,
  ]);
  const yDomain = $derived<[number, number]>([
    0,
    Math.max(...years.map((y) => Math.max(y.count, y.shown))) * 1.04,
  ]);

  const tip = (y: Year): TipText => ({
    title: formatDay(y.day),
    rows: [
      { label: COUNT.label, value: formatCount(y.count), colour: COUNT.colour },
      { label: SHOWN.label, value: formatCount(y.shown), colour: SHOWN.colour },
      {
        label: "Short of the count",
        value:
          y.missing > 0
            ? `${formatCount(y.missing)} · ${formatPercent(y.missing / y.count)}`
            : y.missing === 0
              ? "none"
              : formatSigned(y.missing),
      },
      ...(y.ownStatement ? [] : [{ label: `Count read from the ${y.statedIn} statement` }]),
    ],
  });
</script>

<div class="font-chart space-y-2" bind:clientWidth={width}>
  {#if narrow}
    <Key
      items={ends.map((e) => ({ label: `${e.label} ${formatCount(e.value)}`, colour: e.colour }))}
      mark="line"
      label="The two counts, and each at {formatDay(last.day)}"
    />
  {/if}
  <div class={narrow ? "h-[320px]" : "h-[360px]"}>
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
        {@const ruleX = xs(register.ceasing.earliest)}
        <Svg aria-hidden="true">
          <Axis
            placement="left"
            grid
            tickMarks={false}
            ticks={5}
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

          <Area
            y0={(y: Year) => Math.min(y.count, y.shown)}
            y1="count"
            fill={tint(COLOUR.context)}
          />
          <line
            x1={ruleX}
            x2={ruleX}
            y1="0"
            y2={context.height}
            stroke={ink.secondary}
            stroke-dasharray="3 3"
          />
          {#if hovered}
            <line
              x1={xs(hovered.day)}
              x2={xs(hovered.day)}
              y1="0"
              y2={context.height}
              stroke={ink.primary}
              stroke-opacity="0.4"
            />
          {/if}
          <Spline y="shown" stroke={SHOWN.colour} strokeWidth={SHOWN.width} />
          <Spline y="count" stroke={COUNT.colour} strokeWidth={COUNT.width} />

          <!-- The two gaps spelt out over the count's line: a bracket down to the data's. -->
          <Annotation
            x={xs(widest.day) - 5}
            y={ys(widest.count) - 38}
            text={[
              `${formatCount(widest.missing)} firms`,
              `short, ${formatPercentWhole(widest.missing / widest.count)}`,
            ]}
            span={{
              x1: xs(widest.day),
              y1: ys(widest.count) + DOT + 2,
              x2: xs(widest.day),
              y2: ys(widest.shown),
            }}
          />
          {#if lastShort}
            <Annotation
              x={xs(lastShort.day) + 5}
              y={ys(lastShort.count) - 12}
              text="{formatCount(lastShort.missing)} short, {formatPercentWhole(
                lastShort.missing / lastShort.count,
              )}"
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
            y={context.height - 24}
            text={[`${earliest}: first`, "ceasing day on record"]}
            anchor="end"
          />

          {#if hovered}
            <circle
              cx={xs(hovered.day)}
              cy={ys(hovered.shown)}
              r="5"
              fill={SHOWN.colour}
              stroke={ink.primary}
            />
          {/if}
          <!-- One dot for each reading of the count; hollow where a later statement gives it. -->
          {#each years as y (y.year)}
            <circle
              cx={xs(y.day)}
              cy={ys(y.count)}
              r={y === hovered ? DOT + 1 : DOT}
              fill={y.ownStatement ? COUNT.colour : ink.hollow}
              stroke={COUNT.colour}
              stroke-width={COUNT.width}
            />
          {/each}

          {#each narrow ? [] : ends as end, i (end.label)}
            {@const x = xs(last.day) + 10}
            {@const y = (ys(last.count) + ys(last.shown)) / 2 + (i - 0.5) * 18}
            <line
              x1={x}
              x2={x + 14}
              y1={y}
              y2={y}
              stroke={end.colour}
              stroke-width={end.width}
              stroke-linecap="round"
            />
            <text x={x + 20} {y} dy="0.32em" class="mark-label" fill={ink.primary}
              >{end.label} <tspan class="font-semibold">{formatCount(end.value)}</tspan></text
            >
          {/each}
        </Svg>
        <Tooltip.Root classes={ROOT}>
          {#snippet children({ data }: { data: Year })}
            <TipRows {...tip(data)} />
          {/snippet}
        </Tooltip.Root>
        <ArrowKeys
          label="Two lines of firms on the register at each 31 March: the Registrar's count, {formatCount(
            widest.count,
          )} in {widest.year} and {formatCount(
            last.count,
          )} in {last.year}, and the firms the data still shows as registered that day, {formatCount(
            widest.shown,
          )} and {formatCount(
            last.shown,
          )}. The first ceasing day on record is {earliest}. Left and right arrows move between years; the table view has every count."
          lines={[years]}
          at={context.tooltip.data ?? undefined}
          choose={(data: Year | undefined) => {
            if (data === undefined) context.tooltip.hide();
            else context.tooltip.show({ data });
          }}
          {tip}
        />
      {/snippet}
    </Chart>
  </div>
</div>
