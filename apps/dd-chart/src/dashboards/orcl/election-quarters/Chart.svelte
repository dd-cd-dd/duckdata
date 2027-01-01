<script lang="ts">
  // A bar a quarter, up or down from zero: the change in clients named against the quarter before.
  // LayerChart lays the chart out, draws the y axis and finds the bar under the pointer; the bars,
  // the years, the polling days and every label are plain SVG on scales of the chart's own size.
  import { scaleBand, scaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink } from "../../../palette";
  import Annotation from "../Annotation.svelte";
  import ArrowKeys from "../ArrowKeys.svelte";
  import {
    COLOUR,
    MISSING_QUARTER,
    MISSING_QUARTER_LABEL,
    quarterStart,
    quarterYear,
  } from "../data";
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
  import TipRows, { type TipText } from "../TipRows.svelte";
  import type { Change, Changes } from "./load";

  let { model }: { model: Changes } = $props();

  const LINE = 14;
  const FROM_FIRST = "from first returns";
  const SEASON = "Same quarter, other years";
  let width = $state(0);
  /** Under about 11 px a quarter: labels on two lines, every other year named. */
  const tight = $derived(width < 580);

  const first = $derived(model.changes[0]?.quarter ?? 0);
  const last = $derived(model.changes.at(-1)?.quarter ?? 0);
  /** Every quarter from the first change to the last, those without one too. */
  const slots = $derived(Array.from({ length: last - first + 1 }, (_, i) => first + i));
  /** The same band the chart is given, so the bars stand where its pointer expects them. */
  const band = () => scaleBand<number>().paddingInner(0.3).paddingOuter(0.4);
  /** A narrow chart writes the label of the unpublished quarter under the years, clear of the bars. */
  const padding = $derived({ left: 40, right: 4, top: tight ? 40 : 26, bottom: tight ? 42 : 24 });
  const lowest = $derived(Math.min(0, ...model.changes.map((c) => c.change)));
  const highest = $derived(Math.max(0, ...model.changes.map((c) => c.change)));
  /** Past the data by the label of the tallest bar, and by those of the falls and the notes under them. */
  const yDomain = $derived<[number, number]>([
    Math.floor((lowest - (tight ? 0.27 : 0.18)) * 20) / 20,
    Math.ceil(highest * 5 + 0.5) / 5,
  ]);

  /** The bars of the election measured from first returns, outlined; the others have their value written. */
  const outlined = $derived(model.elections.filter((e) => e.campaign.fromFirst));
  const valued = $derived(
    model.elections.flatMap((e) => (e.campaign.fromFirst ? [] : [e.campaign, e.after])),
  );
  /** The largest fall with no election behind it: the counter-example, said on the chart. */
  const counter = $derived(
    model.changes
      .filter((c) => c.role === "other" && c.change < 0)
      .toSorted((a, b) => a.change - b.change)[0],
  );

  /** A change to one decimal, for the tooltip: "+85.9%", "−27.0%". */
  const signed = (fraction: number): string => `${formatSigned(fraction * 100, 1)}%`;
  /** What the tooltip says of a bar: what the quarter is to an election, and at most five rows. */
  const tip = (c: Change): TipText => {
    const title = formatQuarter(c.quarter);
    const rows = [
      { label: "Change in clients named", value: signed(c.change) },
      {
        label: "Clients named, before and now",
        value: `${formatCount(c.before)} → ${formatCount(c.now)}`,
      },
      { label: "Firms compared", value: formatCount(c.firms) },
    ];
    const election = model.elections.find((e) => e.campaign === c || e.after === c);
    if (election === undefined) return { title, rows };
    const { campaign, low, high } = election;
    if (campaign === c) rows.push({ label: SEASON, value: `${signed(low)} to ${signed(high)}` });
    rows.push({
      label: "After vs before campaign",
      value: `${formatPercent(campaign.level)} (${plural(campaign.stayed, "firm")})`,
    });
    return {
      title,
      sub: `${campaign === c ? "campaign quarter" : "quarter after the campaign"}${c.fromFirst ? `, ${FROM_FIRST}` : ""}`,
      rows,
    };
  };
</script>

<div class="font-chart space-y-3">
  <Key
    label="What a bar and a line are"
    items={[
      {
        label: "Campaign quarter and the next",
        colour: COLOUR.named,
        gloss: `Outlined: ${outlined.map((e) => quarterYear(e.campaign.quarter)).join()}, measured from first returns`,
      },
      { label: "Other quarters", colour: COLOUR.context },
      {
        label: SEASON,
        colour: COLOUR.reference,
        mark: "line",
        gloss: "Largest fall to largest rise; election quarters left out",
      },
    ]}
  />
  <div>
    <p class="axis-title">Change in clients named on the quarter before</p>
    <div class={tight ? "h-[344px]" : "h-[310px]"} bind:clientWidth={width}>
      <Chart
        data={[...model.changes]}
        x="quarter"
        xScale={band()}
        xDomain={slots}
        y="change"
        {yDomain}
        {padding}
        tooltipContext={{ mode: "band" }}
      >
        {#snippet children({ context })}
          {@const xs = band().domain(slots).range([0, context.width])}
          {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
          {@const bw = xs.bandwidth()}
          {@const gutter = xs.step() - bw}
          {@const left = (q: number): number => (xs(q) ?? 0) - gutter / 2}
          {@const hovered = model.changes.find((c) => c === context.tooltip.data)}
          {@const row = context.height - 6 - (tight ? LINE : 0)}
          <Svg aria-hidden="true">
            <Axis
              placement="left"
              grid
              tickMarks={false}
              ticks={scaleLinear().domain([lowest, highest]).ticks(6)}
              format={(v: number) => formatPercentWhole(v, true)}
              classes={{ tickLabel: "tick" }}
            />

            <!-- The years: a mark where each begins, its name under its quarters. -->
            {#each slots.filter((q) => q === first || q % 4 === 0) as q (q)}
              {@const year = quarterYear(q)}
              {#if q !== first}
                <line
                  x1={left(q)}
                  x2={left(q)}
                  y1={context.height}
                  y2={context.height + 5}
                  stroke={ink.axis}
                />
              {/if}
              {#if !tight || (quarterYear(last) - year) % 2 === 0}
                <text
                  x={(left(q) + left(Math.min(last, year * 4 + 3)) + xs.step()) / 2}
                  y={context.height + 17}
                  text-anchor="middle"
                  class="tick">{year}</text
                >
              {/if}
            {/each}

            <!-- The unpublished quarter and the one after it, which has nothing to be compared with. The
                 label ends at the hatch: beside it, or under the years where the chart is narrow. -->
            <MissingQuarter
              x={left(MISSING_QUARTER)}
              width={2 * xs.step()}
              height={context.height}
              label={false}
            />
            <Annotation
              x={left(MISSING_QUARTER) + (tight ? 2 * xs.step() : -6)}
              y={tight ? context.height + 35 : 12}
              text={tight ? MISSING_QUARTER_LABEL : [MISSING_QUARTER_LABEL, "no comparison"]}
              anchor="end"
            />

            <!-- Polling days, each where it falls in its quarter or just after. -->
            {#each model.elections as e (e.day)}
              {@const q = e.campaign.quarter}
              {@const gone = (e.day - quarterStart(q)) / (quarterStart(q + 1) - quarterStart(q))}
              {@const x = left(q) + gone * xs.step()}
              {@const day = formatDay(e.day)}
              <line
                x1={x}
                x2={x}
                y1="-5"
                y2={ys(0)}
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

            {#each model.changes as c (c.quarter)}
              {@const hollow = outlined.some((e) => e.campaign === c || e.after === c)}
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

            <!-- Beside each campaign's bar, the same calendar quarter in other years: capped, or where
                 the gap between bars has no room for caps, with ends that reach across the bar, so
                 it cannot be taken for a polling day. -->
            {#each model.elections as e (e.day)}
              {@const x = left(e.campaign.quarter)}
              {@const [from, to] = gutter < 5.5 ? [x, x + gutter / 2 + bw] : [x - 2.5, x + 2.5]}
              <path
                d="M{from},{ys(e.high)}H{to}M{x},{ys(e.high)}V{ys(e.low)}M{from},{ys(e.low)}H{to}"
                fill="none"
                stroke={COLOUR.reference}
                stroke-width={tight ? 1 : 1.5}
              />
            {/each}

            <!-- The value at the bar's end, from its left edge on, so a fall's runs under the rise
                 beside it and a rise's stands clear of the polling day. -->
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
            {#each outlined as { campaign } (campaign.quarter)}
              {@const x = xs(campaign.quarter) ?? 0}
              <Annotation
                {x}
                y={row}
                text={FROM_FIRST}
                to={{ x: x + bw / 2, y: ys(Math.min(0, campaign.change)) }}
              />
            {/each}
            {#if counter !== undefined}
              {@const right = (xs(counter.quarter) ?? 0) + bw}
              {@const fall = `${formatQuarter(counter.quarter)}: ${formatPercentWhole(counter.change)},`}
              {@const text = tight ? [fall, "no election"] : [`${fall} no election`]}
              <Annotation
                x={Math.max(textWidth(FROM_FIRST) + 16, right - Math.max(...text.map(textWidth)))}
                y={row}
                {text}
                to={{ x: right - bw / 2, y: ys(counter.change) }}
              />
            {/if}
          </Svg>
          <Tooltip.Root classes={ROOT}>
            {#snippet children({ data }: { data: Change })}
              <TipRows {...tip(data)} />
            {/snippet}
          </Tooltip.Root>
          <ArrowKeys
            label="Bars of the change in clients named from one quarter to the next among the same firms, {formatQuarters(
              first,
              last,
            )}, with the quarters of {formatCount(
              model.elections.length,
            )} general election campaigns and the quarters after them picked out. Left and right arrows move between quarters; the table view has every figure."
            lines={[model.changes]}
            at={context.tooltip.data ?? undefined}
            choose={(data: Change | undefined) => {
              if (data === undefined) context.tooltip.hide();
              else context.tooltip.show({ data });
            }}
            {tip}
          />
        {/snippet}
      </Chart>
    </div>
  </div>
</div>
