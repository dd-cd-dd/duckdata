<script lang="ts">
  // Two lines over twelve 31 Marches: the Registrar's head count, and today's profiles that their own
  // dates put on the register that day. The band between them is what the profiles fall short by: a
  // difference of two counts, so no label calls it a number of firms. LayerChart lays out, draws the
  // axes and finds the year under the pointer; the marks and their labels are plain SVG, placed from
  // the lines themselves so that they clear them at any width.
  import { scaleLinear, type ScaleLinear } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip } from "layerchart";
  import { ink, palette } from "../../../palette";
  import {
    formatCount,
    formatDay,
    formatFinancialYear,
    formatShare,
    formatSigned,
    plural,
    textWidth,
  } from "../format";
  import Key from "../Key.svelte";
  import { ROOT } from "../Tip.svelte";
  import type { Register, Year } from "./load";

  let { register }: { register: Register } = $props();

  type Scale = ScaleLinear<number, number>;
  const OFFICIAL = palette.categorical[0];
  const PROFILES = ink.primary;
  const BAND = "counted, but no profile now";
  const LINE = 15;

  const years = $derived(register.years);
  const first = $derived(years[0]);
  const last = $derived(years.at(-1) ?? years[0]);
  /** The two years whose gap is spelt out: the widest, and the last before the lines meet. */
  const widest = $derived(register.widest);
  const lastShort = $derived(register.lastShort);
  const short = $derived(years.filter((y) => y.missing > 0));
  const over = $derived(years.filter((y) => y.missing < 0));
  const overBy = $derived(over.map((y) => -y.missing));

  let width = $state(0);
  const narrow = $derived(width > 0 && width < 560);
  /** The names at the lines' right ends, the higher line's first; in a key above a narrow chart. */
  const ends = $derived(
    [
      { label: narrow ? "Official" : "Official count", value: last.official, colour: OFFICIAL },
      { label: "Profiles", value: last.profiles, colour: PROFILES },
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
      `Two lines of firms on the register at each 31 March, ${String(first.year)} to ${String(last.year)}: the official count, ${formatCount(first.official)} rising to ${formatCount(last.official)}, and today's profiles that their own dates put on the register that day, ${formatCount(first.profiles)} rising to ${formatCount(last.profiles)}.`,
      ...(short.length > 0
        ? [
            `The profiles fall short of the count by up to ${formatCount(widest.missing)} at the 31 Marches of ${String(short[0]?.year ?? first.year)} to ${String(short.at(-1)?.year ?? first.year)}.`,
          ]
        : []),
      ...(over.length > 0
        ? [
            `They run ${[...new Set([Math.min(...overBy), Math.max(...overBy)])].map(formatCount).join(" to ")} over it from ${String(over[0]?.year ?? last.year)}.`,
          ]
        : []),
      "The table view has every count.",
    ].join(" "),
  );

  const xDomain = $derived<[number, number]>([first.day - 75, last.day + 30]);
  const peak = $derived(Math.max(...years.map((y) => Math.max(y.official, y.profiles))));
  const yTicks = $derived(scaleLinear().domain([0, peak]).ticks(5));
  const yDomain = $derived<[number, number]>([0, Math.ceil((peak + 5) / 20) * 20]);

  /** Either count on any day, along its line. */
  const along = (pick: (y: Year) => number): Scale =>
    scaleLinear()
      .domain(years.map((y) => y.day))
      .range(years.map(pick))
      .clamp(true);
  const officialAt = $derived(along((y) => y.official));
  const profilesAt = $derived(along((y) => y.profiles));
  /** The band's two edges, with a point where the lines cross: it ends there, as the shortfall does. */
  const edges = $derived(
    years.flatMap((y, i): { day: number; top: number; floor: number }[] => {
      const next = years[i + 1];
      const here = { day: y.day, top: y.official, floor: Math.min(y.official, y.profiles) };
      if (next === undefined || y.missing * next.missing >= 0) return [here];
      const t = y.missing / (y.missing - next.missing);
      const meet = y.official + t * (next.official - y.official);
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

  /** The px between `from` and `to`, sampled finely enough to meet every year between them. */
  const across = (xs: Scale, from: number, to: number): number[] =>
    Array.from({ length: 17 }, (_, i) => xs.invert(from + ((to - from) * i) / 16));
  /** The lowest baseline at which text from `from` to `to` px stands clear above the official line. */
  const clearAbove = (xs: Scale, ys: Scale, from: number, to: number): number =>
    Math.min(...across(xs, from, to).map((day) => ys(officialAt(day)))) - 10;
  /**
   * Where the band's name fits inside it: of the windows tall enough for text, the one nearest the
   * middle of the years that fall short, away from the labels at either end.
   */
  function inBand(xs: Scale, ys: Scale): { x: number; y: number } | undefined {
    const half = textWidth(BAND) / 2 + 8;
    const middle = xs((widest.day + (lastShort ?? last).day) / 2);
    return years
      .slice(1, -1)
      .flatMap((y) => [y.day, y.day + 122, y.day + 244])
      .map((day) => {
        const days = across(xs, xs(day) - half, xs(day) + half);
        const top = Math.max(...days.map((d) => ys(officialAt(d))));
        const floor = Math.min(...days.map((d) => ys(Math.min(officialAt(d), profilesAt(d)))));
        return { x: xs(day), y: (top + floor) / 2, room: floor - top };
      })
      .filter((spot) => spot.room >= 28)
      .toSorted((a, b) => Math.abs(a.x - middle) - Math.abs(b.x - middle))[0];
  }
  /** `text` broken into lines no wider than `max` px. */
  const wrap = (text: string, max: number): string[] =>
    text.split(" ").reduce<string[]>((lines, word) => {
      const line = lines.at(-1);
      return line !== undefined && textWidth(`${line} ${word}`) <= max
        ? [...lines.slice(0, -1), `${line} ${word}`]
        : [...lines, word];
    }, []);
</script>

<div class="space-y-2" bind:clientWidth={width}>
  {#if narrow}
    <Key
      items={ends.map((e) => ({ label: `${e.label} ${formatCount(e.value)}`, colour: e.colour }))}
      mark="line"
      label="The two counts, and each at {formatDay(last.day)}"
    />
  {/if}
  <div class="font-chart h-[360px]" role="img" aria-label={spoken}>
    <Chart
      data={[...years]}
      x="day"
      y="official"
      {xDomain}
      {yDomain}
      {padding}
      tooltipContext={{ mode: "bisect-x" }}
    >
      {#snippet children({ context })}
        {@const xs = scaleLinear().domain(xDomain).range([0, context.width])}
        {@const ys = scaleLinear().domain(yDomain).range([context.height, 0])}
        {@const hovered = years.find((y) => y === context.tooltip.data)}
        {@const named = inBand(xs, ys)}
        {@const ruleX = xs(register.earliestCeased)}
        {@const ruleLines = wrap(
          `${formatDay(register.earliestCeased)}: the earliest ceasing day on any profile; ${formatCount(register.ceased)} profiles have one. Firms that left for good before it have no profile, and so no returns.`,
          Math.min(310, ruleX - 8 - xs(years[2]?.day ?? first.day)),
        )}
        {@const gapLines = [
          `${formatCount(widest.missing)} fewer profiles`,
          `${formatCount(widest.profiles)} against ${formatCount(widest.official)}${narrow ? "" : " counted"}`,
        ]}
        {@const gapX = Math.max(0, xs(widest.day) - 6)}
        {@const gapY = clearAbove(
          xs,
          ys,
          gapX,
          gapX + Math.max(...gapLines.map((l) => textWidth(l))) + 14,
        )}
        {@const endsY = (ys(last.official) + ys(last.profiles)) / 2}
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

          <!-- The day from which a profile that ceases stays published. -->
          <line
            x1={ruleX}
            x2={ruleX}
            y1="0"
            y2={context.height}
            stroke={ink.mixed}
            stroke-dasharray="3 3"
          />
          {#each ruleLines as line, i (i)}
            <text
              x={ruleX - 8}
              y={context.height - 12 - (ruleLines.length - 1 - i) * LINE}
              text-anchor="end"
              class="mark-label stroke-surface stroke-[3px] [paint-order:stroke]"
              fill={ink.secondary}>{line}</text
            >
          {/each}

          <path d={band(xs, ys)} fill={OFFICIAL} fill-opacity="0.32" />
          {#if named}
            <text
              x={named.x}
              y={named.y}
              dy="0.32em"
              text-anchor="middle"
              class="mark-label"
              fill={ink.primary}>{BAND}</text
            >
          {/if}
          <!-- The official count, the register's true size, lies over the profiles where they meet. -->
          <path
            d={path(xs, ys, (y) => y.profiles)}
            fill="none"
            stroke={PROFILES}
            stroke-width="2"
            stroke-linejoin="round"
            stroke-linecap="round"
          />
          <path
            d={path(xs, ys, (y) => y.official)}
            fill="none"
            stroke={OFFICIAL}
            stroke-width="3"
            stroke-linejoin="round"
            stroke-linecap="round"
          />

          <!-- The two gaps spelt out: a tie between the year's two points, and its size above them. -->
          <line
            x1={xs(widest.day)}
            x2={xs(widest.day)}
            y1={ys(widest.profiles)}
            y2={gapY + 5}
            stroke={ink.primary}
          />
          {#each gapLines as line, i (i)}
            <text
              x={gapX}
              y={gapY - (gapLines.length - 1 - i) * LINE}
              class={[
                "mark-label stroke-surface stroke-[3px] [paint-order:stroke]",
                i === 0 && "font-semibold",
              ]}
              fill={ink.primary}>{line}</text
            >
          {/each}
          {#if lastShort}
            <line
              x1={xs(lastShort.day)}
              x2={xs(lastShort.day)}
              y1={ys(lastShort.profiles)}
              y2={ys(lastShort.official) - 8}
              stroke={ink.primary}
            />
            <text
              x={xs(lastShort.day) + 4}
              y={ys(lastShort.official) - 13}
              text-anchor="end"
              class="mark-label stroke-surface stroke-[3px] font-semibold [paint-order:stroke]"
              fill={ink.primary}>{formatCount(lastShort.missing)} fewer</text
            >
          {/if}

          {#each years as y (y.year)}
            <!-- No point for the profiles where it would sit on the official one and hide it. -->
            {#if Math.abs(ys(y.official) - ys(y.profiles)) >= 7}
              <circle cx={xs(y.day)} cy={ys(y.profiles)} r="3" fill={PROFILES} />
            {/if}
            <!-- Hollow where the year's own statement is not on GOV.UK and a later one gives the count. -->
            <circle
              cx={xs(y.day)}
              cy={ys(y.official)}
              r={y.ownStatement ? 4 : 3.5}
              fill={y.ownStatement ? OFFICIAL : ink.hollow}
              stroke={OFFICIAL}
              stroke-width={y.ownStatement ? 0 : 2}
            />
          {/each}

          {#each narrow ? [] : ends as end, i (end.label)}
            {@const y = endsY + (i - (ends.length - 1) / 2) * 18}
            <line
              x1={xs(last.day) + 10}
              x2={xs(last.day) + 22}
              y1={y}
              y2={y}
              stroke={end.colour}
              stroke-width="3"
              stroke-linecap="round"
            />
            <text x={xs(last.day) + 28} {y} dy="0.32em" class="mark-label" fill={ink.primary}
              >{end.label} <tspan class="font-semibold">{formatCount(end.value)}</tspan></text
            >
          {/each}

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
            <circle
              cx={xs(hovered.day)}
              cy={ys(hovered.profiles)}
              r="4.5"
              fill={PROFILES}
              stroke={ink.surface}
              stroke-width="1.5"
              pointer-events="none"
            />
            <circle
              cx={xs(hovered.day)}
              cy={ys(hovered.official)}
              r="5.5"
              fill={OFFICIAL}
              stroke={ink.primary}
              stroke-width="1.5"
              pointer-events="none"
            />
          {/if}
        </Svg>
        <!-- A narrow chart has no room beside the pointer: there the box stands under the chart. -->
        <Tooltip.Root
          classes={ROOT}
          x={narrow ? 0 : "pointer"}
          y={narrow ? context.height + padding.top + padding.bottom + 6 : "pointer"}
          contained={narrow ? false : "container"}
        >
          {#snippet children({ data }: { data: Year })}
            <p class="text-[13px] font-semibold">
              {formatDay(data.day)}
              <span class="font-normal text-secondary">end of {formatFinancialYear(data.year)}</span
              >
            </p>
            <table class="mt-1 w-full tabular-nums">
              <tbody>
                <tr>
                  <td class="pr-3">
                    <span
                      class="mr-1.5 inline-block size-2.5 rounded-full"
                      style:background-color={OFFICIAL}
                    ></span>Official count
                  </td>
                  <td class="pr-2 text-right">{formatCount(data.official)}</td>
                  <td></td>
                </tr>
                <tr>
                  <td class="pr-3">
                    <!-- The figure's ink, near white where the reader's system is dark, ringed in the box's own. -->
                    <span
                      class="mr-1.5 inline-block rounded-full border border-current align-[-1px]"
                      ><span
                        class="on-figure block size-2 rounded-full"
                        style:background-color={PROFILES}
                      ></span></span
                    >Profiles on the register
                  </td>
                  <td class="pr-2 text-right">{formatCount(data.profiles)}</td>
                  <td class="text-right text-secondary"
                    >{data.missing > 0 ? formatShare(data.profiles, data.official) : ""}</td
                  >
                </tr>
                <tr class="border-t border-hairline font-semibold">
                  {#if data.missing > 0}
                    <td class="pt-0.5 pr-3">Profiles short of the count</td>
                    <td class="pt-0.5 pr-2 text-right">{formatCount(data.missing)}</td>
                    <td class="pt-0.5 text-right font-normal text-secondary"
                      >{formatShare(data.missing, data.official)}</td
                    >
                  {:else}
                    <td class="pt-0.5 pr-3">Profiles over the count</td>
                    <td class="pt-0.5 pr-2 text-right">{formatCount(-data.missing)}</td>
                    <td></td>
                  {/if}
                </tr>
              </tbody>
            </table>
            <p class="mt-1 max-w-60 whitespace-normal text-secondary">
              {#if data.change === undefined}
                The first official count, days after the register opened{data.datedLater > 0
                  ? `: ${plural(data.datedLater, "more profile has", "more profiles have")} a record made by this day and a later registration date, so this gap is the least sure`
                  : ""}.
              {:else}
                Official count {formatSigned(data.change)} on the year before.
              {/if}
              Stated in the {data.statedIn} statement{data.ownStatement
                ? ""
                : `, in a sentence that can be read two ways: that of ${formatFinancialYear(data.year)} is not on GOV.UK`}.
              {#if data.file}
                The register file made after {formatDay(data.file.newest)} names {plural(
                  data.file.names,
                  "firm",
                )}: {data.file.withoutProfile > 0
                  ? `${formatCount(data.file.withoutProfile)} have no profile now`
                  : "each has a profile"}, and {plural(data.file.countedNotNamed, "profile")} counted
                here {data.file.countedNotNamed === 1 ? "is" : "are"} not in it.
              {/if}
              {#if data.missing < 0}
                {plural(-data.missing, "profile")} more than the Registrar counted: the two are not quite
                one definition.
              {/if}
            </p>
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  </div>
</div>
