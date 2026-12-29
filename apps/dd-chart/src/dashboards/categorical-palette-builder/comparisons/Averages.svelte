<script lang="ts">
  import { Chart, Circle, Layer, Line, Rect, Text } from "layerchart";
  import { MediaQuery } from "svelte/reactivity";
  import { ink, labelInk } from "../../../palette";
  import { averageDistance, averageFrom } from "../../palette/colour";
  import { palette } from "../../palette/palette.svelte";
  import { mean, named, pairsOf, standingsOf, type Named } from "./pairs";

  // Where the palette's averages come from: each colour's distances to the others and to the background,
  // and what each colour did to the average when it joined. All three charts share one ΔE scale.
  interface Row extends Named {
    /** The bar, in ΔE. */
    readonly value: number;
    /** The distances the bar is the mean of; none where it is itself a distance. */
    readonly from: readonly (Named & { readonly distance: number })[];
  }

  const DISC = 15;
  const BAR = 12;
  const TICKS = 25;
  const PAD = { top: 20, left: 30, right: 44, bottom: 20 } as const;

  const colours = $derived(named(palette.colors));
  const standings = $derived(standingsOf(colours, palette.page));
  const pairs = $derived(pairsOf(colours));
  const toOthers = $derived(
    standings.map(({ name, hex, average }): Row => ({
      name,
      hex,
      value: average,
      from: pairs
        .flatMap(({ a, b, distance }) =>
          a.name === name ? [{ ...b, distance }] : b.name === name ? [{ ...a, distance }] : [],
        )
        .toSorted((a, b) => a.distance - b.distance),
    })),
  );
  const toPage = $derived(
    standings.map(({ name, hex, fromPage }): Row => ({ name, hex, value: fromPage, from: [] })),
  );
  const reach = $derived(
    Math.max(TICKS, ...pairs.map((p) => p.distance), ...standings.map((s) => s.fromPage)) * 1.02,
  );
  const ticks = $derived(
    Array.from({ length: Math.floor(reach / TICKS) + 1 }, (_, i) => i * TICKS),
  );

  /** From the second colour on: its average to the colours before it, and that of all so far. */
  const steps = $derived(
    colours.slice(1).map((colour, i) => {
      const before = palette.colors.slice(0, i + 1);
      const average = averageDistance([...before, colour.hex]);
      return {
        ...colour,
        joins: averageFrom(colour.hex, before),
        average,
        rises: i > 0 && average > averageDistance(before) + 1e-9,
      };
    }),
  );
  const rising = $derived(steps.filter((s) => s.rises).map((s) => s.name));
  const weakest = $derived(standings.reduce((a, b) => (b.average < a.average ? b : a)));
  const without = $derived(
    averageDistance(standings.filter((s) => s !== weakest).map((s) => s.hex)),
  );
  const and = new Intl.ListFormat("en-GB");

  /** Each disc's lane, counted up from the bar: the lowest where it touches no other. */
  function lanesOf(from: Row["from"], width: number): number[] {
    const ends: number[] = [];
    return from.map(({ distance }) => {
      const at = (distance / reach) * width;
      const free = ends.findIndex((end) => at - end >= DISC + 1);
      const lane = free < 0 ? ends.length : free;
      ends[lane] = at;
      return lane;
    });
  }

  /** Tailwind's lg: the three charts stand beside each other, so their rows and heights agree. */
  const beside = new MediaQuery("min-width: 64rem");
  let width = $state(0);
  const lanes = $derived(
    toOthers.map((row) => lanesOf(row.from, Math.max(1, width - PAD.left - PAD.right))),
  );
  /** Tall enough for the fullest row's lanes. */
  const rowHeight = $derived((Math.max(...lanes.flat()) + 1) * (DISC + 1) + BAR + 12);
</script>

{#snippet rows(list: readonly Row[], rowHeight: number)}
  {@const average = mean(list.map((r) => r.value))}
  {@const least = Math.min(...list.map((r) => r.value))}
  <div style:height="{rowHeight * list.length + PAD.top + PAD.bottom}px">
    <Chart padding={PAD}>
      {#snippet children({ context })}
        <!-- The width is below 0 until the chart is measured: nothing but the padding. -->
        {@const x = (value: number) => (value / reach) * Math.max(0, context.width)}
        <Layer type="svg">
          {#each ticks as tick (tick)}
            <Line
              x1={x(tick)}
              x2={x(tick)}
              y1={0}
              y2={context.height}
              stroke={ink.hairline}
              strokeWidth={1}
            />
            <Text
              x={x(tick)}
              y={context.height + 15}
              value={String(tick)}
              textAnchor="middle"
              fontSize={11}
            />
          {/each}
          {#each list as row, i (row.name)}
            {@const bottom = rowHeight * (i + 1) - 6}
            <g data-row={row.name}>
              <Rect x={-PAD.left} y={bottom - 18} width={22} height={18} fill={row.hex} />
              <Text
                x={11 - PAD.left}
                y={bottom - 4}
                value={row.name}
                textAnchor="middle"
                fontSize={13}
                fill={labelInk(row.hex)}
              />
              <Rect x={0} y={bottom - BAR} width={x(row.value)} height={BAR} fill={row.hex} />
              {#if row.value === least}
                <Rect
                  x={context.width + 5}
                  y={bottom - 16}
                  width={PAD.right - 5}
                  height={18}
                  fill={ink.primary}
                />
              {/if}
              <Text
                x={context.width + PAD.right - 4}
                y={bottom - 2}
                value={row.value.toFixed(1)}
                textAnchor="end"
                fontSize={13}
                font-weight="600"
                fill={row.value === least ? labelInk(palette.ink) : ink.primary}
                class="tabular-nums"
              />
            </g>
          {/each}
          <Line
            x1={x(average)}
            x2={x(average)}
            y1={-4}
            y2={context.height}
            stroke={ink.primary}
            strokeWidth={1.5}
          />
          <Text
            x={x(average)}
            y={-8}
            value="Average {average.toFixed(1)}"
            textAnchor="middle"
            fontSize={12}
            font-weight="600"
          />
          {#each list as row, i (row.name)}
            {#each row.from as other, j (other.name)}
              {@const cy =
                rowHeight * (i + 1) - 6 - BAR - 2 - DISC / 2 - (lanes[i]?.[j] ?? 0) * (DISC + 1)}
              <g data-disc="{row.name} {other.name}">
                <title>{row.name} to {other.name}: ΔE {other.distance.toFixed(1)}</title>
                <Circle cx={x(other.distance)} {cy} r={DISC / 2} fill={other.hex} />
                <Text
                  x={x(other.distance)}
                  y={cy + 4}
                  value={other.name}
                  textAnchor="middle"
                  fontSize={11}
                  fill={labelInk(other.hex)}
                />
              </g>
            {/each}
          {/each}
        </Layer>
      {/snippet}
    </Chart>
  </div>
{/snippet}

<div class="font-chart grid gap-x-8 gap-y-8 lg:grid-cols-[1.4fr_1fr_1fr]">
  <figure class="min-w-0 space-y-2" bind:clientWidth={width}>
    <figcaption class="text-sm lg:min-h-20">
      <strong class="block">Distance to the other colours</strong>
      Discs are the six others at their ΔE from the row's colour. The bar is their average.
    </figcaption>
    {@render rows(toOthers, rowHeight)}
  </figure>
  <figure class="min-w-0 space-y-2">
    <figcaption class="text-sm lg:min-h-20">
      <strong class="block">Distance to the background</strong>
      ΔE from the figure background, <span class="font-mono">{palette.page}</span>. A short bar is a
      colour that fades into it.
    </figcaption>
    {@render rows(toPage, beside.current ? rowHeight : 28)}
  </figure>
  <figure class="min-w-0 space-y-2">
    <figcaption class="text-sm lg:min-h-20">
      <strong class="block">As colours are added</strong>
      Bar: the new colour's average ΔE to those before it. Line: the average of all so far. A bar below
      the last point pulls it down.
    </figcaption>
    <div
      style:height="{(beside.current ? rowHeight * colours.length : 240) + PAD.top + PAD.bottom}px"
    >
      <Chart padding={{ top: PAD.top, left: 24, bottom: PAD.bottom }}>
        {#snippet children({ context })}
          {@const y = (value: number) => context.height * (1 - value / reach)}
          {@const band = Math.max(0, context.width) / steps.length}
          <Layer type="svg">
            {#each ticks as tick (tick)}
              <Line
                x1={0}
                x2={context.width}
                y1={y(tick)}
                y2={y(tick)}
                stroke={ink.hairline}
                strokeWidth={1}
              />
              <Text x={-6} y={y(tick) + 4} value={String(tick)} textAnchor="end" fontSize={11} />
            {/each}
            {#each steps as step, i (step.name)}
              <g data-step={step.name}>
                <title>
                  Colour {step.name}: ΔE {step.joins.toFixed(1)} to those before it, {step.average.toFixed(
                    1,
                  )} for all so far
                </title>
                <Rect
                  x={band * (i + 0.15)}
                  y={y(step.joins)}
                  width={band * 0.7}
                  height={context.height - y(step.joins)}
                  fill={step.hex}
                />
                <Text
                  x={band * (i + 0.5)}
                  y={context.height - 6}
                  value={step.joins.toFixed(1)}
                  textAnchor="middle"
                  fontSize={11}
                  fill={labelInk(step.hex)}
                  class="tabular-nums"
                />
                <Text
                  x={band * (i + 0.5)}
                  y={context.height + 15}
                  value={i === 0 ? "1 and 2" : `+ ${step.name}`}
                  textAnchor="middle"
                  fontSize={11}
                />
              </g>
            {/each}
            {#each steps as step, i (step.name)}
              {@const last = steps[i - 1]}
              {#if last}
                <Line
                  x1={band * (i - 0.5)}
                  x2={band * (i + 0.5)}
                  y1={y(last.average)}
                  y2={y(step.average)}
                  stroke={ink.primary}
                  strokeWidth={2}
                />
              {/if}
              <Circle cx={band * (i + 0.5)} cy={y(step.average)} r={4} fill={ink.primary} />
              <Text
                x={band * (i + 0.5)}
                y={y(Math.max(step.average, step.joins)) - 9}
                value={step.average.toFixed(1)}
                textAnchor="middle"
                fontSize={12}
                font-weight="600"
                stroke={ink.surface}
                strokeWidth={4}
                paint-order="stroke"
                class="tabular-nums"
              />
            {/each}
          </Layer>
        {/snippet}
      </Chart>
    </div>
  </figure>
</div>
<p class="max-w-4xl text-sm tabular-nums" data-verdict>
  Colour {weakest.name} is the closest to the others: {weakest.average.toFixed(1)} on average. Without
  it the average goes from {averageDistance(palette.colors).toFixed(1)} to {without.toFixed(1)}.
  {#if rising.length === 0}
    In this order the average never rises as colours are added.
  {:else}
    In this order {and.format(rising.map((name) => `colour ${name}`))}
    {rising.length === 1 ? "raises" : "raise"} the average. Sorting the palette by average distance ends
    that.
  {/if}
</p>
