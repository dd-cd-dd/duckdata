<script lang="ts">
  // A bar a quarter, up or down from zero: the change in clients named against the quarter before.
  // LayerChart lays the chart out, draws the y axis and finds the bar under the pointer; the bars,
  // the years and every label are plain SVG on scales of the chart's own size.
  import { scaleBand, scaleLinear, type ScaleBand, type ScaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import { OUTCOMES, quarterOf, quarterStart, quarterYear, toDate } from "../data";
  import {
    formatCount,
    formatDay,
    formatPercent,
    formatQuarter,
    formatQuarterMonths,
    formatSigned,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import { OTHERS } from "../neutral";
  import { ROOT } from "../Tip.svelte";
  import { ELECTIONS, FLAGS, level, type Change, type Changes, type Flag } from "./load";

  let { model }: { model: Changes } = $props();

  /**
   * The campaign quarters take the colour the dashboard gives a nil return, being the quarters with
   * the most of them, and the quarters after the colour of a return that names clients.
   */
  const COLOUR: Readonly<Record<Flag, string>> = {
    election: OUTCOMES.nil.colour,
    after: OUTCOMES.clients.colour,
    other: OTHERS,
  };
  /** A vote a reader might expect to show as the elections do: outside knowledge, as they are. */
  const EVENTS = [{ quarter: quarterOf(2016, 2), text: "EU referendum" }] as const;
  const LINE = 14;
  const ANCHORS = ["start", "end", "middle"] as const;

  /** A line of text on the plot, and the box it takes: left, top, right, bottom. */
  interface Mark {
    readonly x: number;
    readonly y: number;
    readonly anchor: (typeof ANCHORS)[number];
    readonly text: string;
    readonly strong: boolean;
  }
  type Box = readonly [left: number, top: number, right: number, bottom: number];
  const boxOf = (m: Mark): Box => {
    const wide = textWidth(m.text) * (m.strong ? 1.08 : 1);
    const left = m.anchor === "start" ? m.x : m.anchor === "end" ? m.x - wide : m.x - wide / 2;
    return [left, m.y - 11, left + wide, m.y + 3];
  };

  let width = $state(0);
  /** Under about 11 px a quarter: whole percentages, dates on two lines, every other year. */
  const tight = $derived(width < 580);

  const lowest = $derived(Math.min(0, ...model.changes.map((c) => c.change)));
  const highest = $derived(Math.max(0, ...model.changes.map((c) => c.change)));
  /** A gridline every 20 points within the data; the domain runs a step past it, for the labels. */
  const yDomain = $derived<[number, number]>([
    Math.floor(lowest * 5 - 0.5) / 5,
    Math.ceil(highest * 5 + 0.5) / 5,
  ]);
  const yTicks = $derived(
    Array.from({ length: 16 }, (_, i) => (i - 5) / 5).filter((t) => t >= lowest && t <= highest),
  );
  const percent = (fraction: number, digits = 0): string =>
    `${formatSigned(fraction * 100, digits)}%`;
  /** The same band the chart is given, so the bars stand where its pointer expects them. */
  const band = () => scaleBand<number>().paddingInner(0.18).paddingOuter(0.1);
  const padding = $derived({ left: 40, right: 4, top: tight ? 40 : 26, bottom: 24 });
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
  const span = $derived(
    `${formatQuarter(model.slots[0] ?? 0)} to ${formatQuarter(model.slots.at(-1) ?? 0)}`,
  );
  const outlined = $derived(model.changes.filter((c) => c.fromFirst));

  /**
   * What is said in grey beyond a bar's end, in order of who gets room first: that a bar is measured
   * from first returns, the largest fall with no election behind it, and the events. `tries` are the
   * wordings to try, the fullest first; `under` is how many lines the bar's own label already takes.
   */
  const notes = $derived.by(() => {
    const digits = tight ? 0 : 1;
    const deepest = model.changes
      .filter((c) => c.flag === "other" && c.change < 0 && !c.fromFirst)
      .toSorted((a, b) => a.change - b.change)[0];
    return [
      ...outlined.map((c) => ({
        change: c,
        under: c.flag === "other" ? 0 : 1,
        tries: [[...(c.flag === "other" ? [percent(c.change, digits)] : []), "from first returns"]],
      })),
      ...(deepest === undefined
        ? []
        : [
            {
              change: deepest,
              under: 0,
              tries: [[percent(deepest.change, digits), "no election"], [percent(deepest.change)]],
            },
          ]),
      ...EVENTS.flatMap((event) => {
        const c = model.changes.find((c) => c.quarter === event.quarter);
        return c?.flag !== "other" || c === deepest || c.fromFirst
          ? []
          : [{ change: c, under: 0, tries: [[percent(c.change, digits), event.text]] }];
      }),
    ];
  });

  /**
   * Every line of text on the plot. The gap's and the eight quarters' always stand; a grey note
   * stands under its bar's end (over it, for a rise) from the bar's left edge, else up to its right
   * edge, else centred, wherever it touches no bar, no line and no text already placed, and is left
   * out where it fits nowhere: the tooltip and the table have its figure all the same.
   */
  function marks(
    xs: ScaleBand<number>,
    ys: ScaleLinear<number, number>,
    plot: { readonly width: number; readonly height: number },
  ): Mark[] {
    const bw = xs.bandwidth();
    const half = (xs.step() - bw) / 2;
    const bars = model.changes.map((c): Box => {
      const x = xs(c.quarter) ?? 0;
      return [x, ys(Math.max(0, c.change)), x + bw, ys(Math.min(0, c.change))];
    });
    const from = (xs(model.gap[0] ?? 0) ?? 0) - half;
    const hatched: Box[] =
      model.gap.length === 0
        ? []
        : [[from, 0, (xs(model.gap.at(-1) ?? 0) ?? 0) + bw + half, plot.height]];
    const polled = ELECTIONS.map((e): Box => {
      const at = dayAt(e.polled);
      const x = (xs(at.quarter) ?? 0) - half + at.gone * xs.step();
      return [x - 1, 0, x + 1, tight ? 7 : ys(0)];
    });
    /** Lines beyond the end of a change's bar, the first nearest it. */
    const stack = (
      c: Change,
      lines: readonly string[],
      anchor: Mark["anchor"],
      under: number,
      strong: boolean,
    ): Mark[] =>
      lines.map((text, i) => ({
        x: (xs(c.quarter) ?? 0) + (anchor === "start" ? 1 : anchor === "end" ? bw - 1 : bw / 2),
        y:
          c.change < 0
            ? ys(c.change) + 14 + (under + i) * LINE
            : ys(c.change) - 5 - (under + i) * LINE,
        anchor,
        text,
        strong,
      }));
    const placed: Mark[] = [
      ...(model.gap.length === 0
        ? []
        : tight
          ? ["2023 Q2", "not published:", "no comparison"]
          : ["2023 Q2 not published:", "no comparison"]
      ).map((text, i): Mark => ({
        x: from - 6,
        y: 12 + i * LINE,
        anchor: "end",
        text,
        strong: false,
      })),
      // The eight quarters the chart is about: the value at the bar's end, from its left edge on, so
      // a fall's runs under the rise beside it and a rise's clear of the polling day's line.
      ...model.changes
        .filter((c) => c.flag !== "other")
        .flatMap((c) => stack(c, [percent(c.change, tight ? 0 : 1)], "start", 0, true)),
    ];
    const taken = [...bars, ...hatched, ...polled, ...placed.map(boxOf)];
    for (const n of notes) {
      const fit = n.tries
        .flatMap((lines) => ANCHORS.map((anchor) => stack(n.change, lines, anchor, n.under, false)))
        .find((lines) =>
          lines.map(boxOf).every(
            ([left, top, right, bottom]) =>
              left >= 0 &&
              right <= plot.width &&
              top >= 0 &&
              bottom <= plot.height &&
              // Two px of air on either side, none above or below: the lines of one note touch.
              !taken.some(
                (t) => left - 2 < t[2] && t[0] < right + 2 && top < t[3] && t[1] < bottom,
              ),
          ),
        );
      if (fit !== undefined) {
        placed.push(...fit);
        taken.push(...fit.map(boxOf));
      }
    }
    return placed;
  }
</script>

<div class="space-y-1">
  <Key
    label="What the quarter is to a general election"
    items={(["election", "after", "other"] as const).map((flag) => ({
      label: FLAGS[flag],
      colour: COLOUR[flag],
    }))}
  />
  {#each outlined as c (c.quarter)}
    <p class="font-chart flex items-center gap-1.5 text-xs">
      <span
        class="inline-block size-2.5 shrink-0 rounded-[2px] border-[1.5px]"
        style:border-color={COLOUR[c.flag]}
        style:background-color={ink.hollow}
      ></span>
      {formatQuarter(c.quarter)}: measured from the firms' first returns, there being no earlier
      ones
    </p>
  {/each}
</div>

<div class="font-chart">
  <p class="axis-title">Change in clients named on the quarter before</p>
  <p class="tick">
    Firms compared with themselves, never from a first return; Policy Connect left out
  </p>
</div>

<div
  class="font-chart h-[380px]"
  bind:clientWidth={width}
  role="img"
  aria-label="Bars of the change in clients named from one quarter to the next among the same firms, {span}, with the quarters of the four general-election campaigns and the quarters after them picked out; the table view has every figure."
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
      <Svg>
        <defs>
          <pattern
            id="orcl-eq-hatch"
            width="5"
            height="5"
            patternUnits="userSpaceOnUse"
            patternTransform="rotate(45)"
          >
            <line x1="0" y1="0" x2="0" y2="5" stroke={ink.hairline} stroke-width="1.5" />
          </pattern>
        </defs>
        <Axis
          placement="left"
          grid
          tickMarks={false}
          ticks={yTicks}
          format={(v: number) => percent(v)}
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
          <rect
            x={from}
            y="0"
            width={left(model.gap.at(-1) ?? 0) + xs.step() - from}
            height={context.height}
            fill="url(#orcl-eq-hatch)"
          />
        {/if}

        <!-- A bar measured from first returns is hollow: the same quarter, on thinner ground. -->
        {#each model.changes as c (c.quarter)}
          {@const inset = c.fromFirst ? 0.75 : 0}
          <rect
            x={(xs(c.quarter) ?? 0) + inset}
            y={ys(Math.max(0, c.change)) + inset}
            width={bw - inset * 2}
            height={Math.max(0, Math.abs(ys(c.change) - ys(0)) - inset * 2)}
            fill={c.fromFirst ? ink.hollow : COLOUR[c.flag]}
            stroke={c.fromFirst ? COLOUR[c.flag] : "none"}
            stroke-width="1.5"
            opacity={hovered === undefined || hovered === c ? 1 : 0.45}
          />
        {/each}
        <line x1="0" x2={context.width} y1={ys(0)} y2={ys(0)} stroke={ink.primary} />

        {#each marks(xs, ys, context) as m, i (i)}
          <text
            x={m.x}
            y={m.y}
            text-anchor={m.anchor}
            class={["mark-label tabular-nums", m.strong && "font-semibold"]}
            fill={m.strong ? ink.primary : ink.secondary}
            stroke={ink.surface}
            stroke-width="3"
            paint-order="stroke">{m.text}</text
          >
        {/each}

        <!-- Polling days, each where it falls in its quarter: outside knowledge, typed into load.ts. -->
        {#each ELECTIONS as e (e.polled)}
          {@const at = dayAt(e.polled)}
          {@const x = left(at.quarter) + at.gone * xs.step()}
          {@const day = formatDay(e.polled)}
          {#if !tight}
            <line x1={x} x2={x} y1="7" y2={ys(0)} stroke={ink.mixed} stroke-dasharray="2 3" />
          {/if}
          <line x1={x} x2={x} y1="-5" y2="7" stroke={ink.primary} />
          {#each tight ? [day.slice(0, -5), day.slice(-4)] : [day] as line, i (i)}
            <text
              {x}
              y={(tight ? -24 : -10) + i * LINE}
              text-anchor="middle"
              class="mark-label"
              fill={ink.primary}>{line}</text
            >
          {/each}
        {/each}
      </Svg>
      <Tooltip.Root classes={ROOT}>
        {#snippet children({ data }: { data: Change })}
          {@const run = model.runs.find((r) => r.after === data)}
          <p class="text-[13px] font-semibold">
            {formatQuarter(data.quarter)}
            <span class="font-normal text-secondary">{formatQuarterMonths(data.quarter)}</span>
          </p>
          {#if data.election !== undefined}
            <p>
              <span
                class="mr-1 inline-block size-2.5 rounded-[2px]"
                style:background-color={COLOUR[data.flag]}
              ></span>{data.flag === "election"
                ? "Quarter of the election campaign"
                : "Quarter after the election campaign"}
            </p>
            <p class="text-secondary">
              Parliament dissolved {formatDay(data.election.dissolved)}, polling day
              {formatDay(data.election.polled)}
            </p>
          {/if}
          {#if data.fromFirst}
            <p class="text-secondary">Measured from the firms' first returns</p>
          {/if}
          <table class="mt-1 w-full tabular-nums">
            <tbody>
              <tr class="font-semibold">
                <td class="pr-3">Change in clients named</td>
                <td class="text-right">{percent(data.change, 1)}</td>
              </tr>
              <tr>
                <td class="pr-3">Clients named, before and now</td>
                <td class="text-right">{formatCount(data.before)} → {formatCount(data.after)}</td>
              </tr>
              <tr>
                <td class="pr-3">Firms compared</td>
                <td class="text-right">{formatCount(data.firms)}</td>
              </tr>
              {#if run !== undefined}
                <tr>
                  <td class="pr-3">Of the level before the campaign</td>
                  <td class="text-right"
                    >{formatPercent(level(run), 0)}
                    <span class="text-secondary"
                      >{formatCount(run.campaign.followed.before)} → {formatCount(
                        run.campaign.followed.now,
                      )} → {formatCount(run.campaign.followed.next)}</span
                    ></td
                  >
                </tr>
              {/if}
              <tr>
                <td class="pr-3">From clients to none</td>
                <td class="text-right"
                  >{formatCount(data.wentToNone)} of {formatCount(data.hadClients)}</td
                >
              </tr>
              <tr>
                <td class="pr-3">From none to clients</td>
                <td class="text-right"
                  >{formatCount(data.cameBack)} of {formatCount(data.hadNone)}</td
                >
              </tr>
              {#if data.joiners > 0}
                <tr>
                  <td class="pr-3">Left out, measured from a first return</td>
                  <td class="text-right">{formatCount(data.joiners)}</td>
                </tr>
              {/if}
              <tr class="border-t border-hairline">
                <td class="pt-0.5 pr-3">Firms with a nil return, of all with one</td>
                <td class="pt-0.5 text-right"
                  >{formatPercent(data.nil / data.filers)}
                  <span class="text-secondary"
                    >{formatCount(data.nil)} of {formatCount(data.filers)}</span
                  ></td
                >
              </tr>
            </tbody>
          </table>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
