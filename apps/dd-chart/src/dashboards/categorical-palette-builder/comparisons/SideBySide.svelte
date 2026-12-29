<script lang="ts">
  import { scaleBand } from "d3-scale";
  import { Axis, Bar, Chart, Circle, Layer, Text, Tooltip } from "layerchart";
  import { ink, labelInk } from "../../../palette";
  import { palette } from "../../palette/palette.svelte";
  import { TIP } from "../../palette/tooltip";
  import { HIGH, RADIUS, WIDE, type Layout } from "./layout";
  import { closest, mean, named, pairsOf, standingsOf, type Named } from "./pairs";

  // The first colours of the palette as bubbles, as bars and in numbers.
  let { layout }: { layout: Layout } = $props();

  interface Mark extends Named {
    readonly x: number;
    readonly y: number;
    readonly height: number;
  }

  const count = $derived(layout.spots.length);
  const marks = $derived(
    named(palette.colors.slice(0, count)).map((colour, i): Mark => ({
      ...colour,
      x: layout.spots[i]?.x ?? 0,
      y: layout.spots[i]?.y ?? 0,
      height: layout.heights[i] ?? 0,
    })),
  );
  const pairs = $derived(pairsOf(marks));
  const worst = $derived(closest(pairs));
  const standings = $derived(standingsOf(named(palette.colors.slice(0, count)), palette.page));
  /** The table's two distances: what each is called, and its value for a colour. */
  const MEASURES = [
    { key: "average", name: "To the others" },
    { key: "fromPage", name: "To the background" },
  ] as const;
  /** The same for all three tables, so a bar's length means the same in each. */
  const longest = $derived(
    Math.max(
      1,
      ...[5, 6, 7].flatMap((n) =>
        standingsOf(named(palette.colors.slice(0, n)), palette.page).flatMap((s) => [
          s.average,
          s.fromPage,
        ]),
      ),
    ),
  );
</script>

{#snippet tip(mark: Mark)}
  {@const near = closest(pairs.filter((p) => p.a.name === mark.name || p.b.name === mark.name))}
  <Tooltip.Header>
    <span class="inline-block size-3" style:background={mark.hex}></span>
    Colour {mark.name}, <span class="font-mono">{mark.hex}</span>
  </Tooltip.Header>
  {#if near}
    <p class="text-xs tabular-nums">
      Closest here: colour {near.a.name === mark.name ? near.b.name : near.a.name}, ΔE
      {near.distance.toFixed(1)}
    </p>
  {/if}
{/snippet}

<article class="font-chart min-w-0 space-y-3" data-count={count}>
  <h3 class="font-semibold">{count} colours</h3>
  <div class="border-b border-l border-axis" style:aspect-ratio="{WIDE} / {HIGH}">
    <Chart
      data={marks}
      x="x"
      y="y"
      xDomain={[0, WIDE]}
      yDomain={[0, HIGH]}
      tooltipContext={{ mode: "manual" }}
    >
      {#snippet children({ context })}
        {@const unit = context.width / WIDE}
        <Layer type="svg">
          {#each marks as mark (mark.name)}
            {@const [cx, cy] = [mark.x * unit, context.height - mark.y * unit]}
            <Circle
              {cx}
              {cy}
              r={RADIUS * unit}
              fill={mark.hex}
              onpointerenter={() => {
                context.tooltip.show({ data: mark });
              }}
              onpointerleave={() => {
                context.tooltip.hide();
              }}
            />
            <Text
              x={cx}
              y={cy}
              value={mark.name}
              textAnchor="middle"
              verticalAnchor="middle"
              fontSize={13}
              fill={labelInk(mark.hex)}
              pointer-events="none"
            />
          {/each}
        </Layer>
        <Tooltip.Root x="data" y="data" xOffset={12} yOffset={12} classes={TIP}>
          {#snippet children({ data }: { data: Mark })}
            {@render tip(data)}
          {/snippet}
        </Tooltip.Root>
      {/snippet}
    </Chart>
  </div>
  <div class="h-56">
    <Chart
      data={marks}
      x="name"
      xScale={scaleBand().paddingInner(0.12).paddingOuter(0.06)}
      y="height"
      yDomain={[0, 1]}
      padding={{ top: 6, left: 36, bottom: 22 }}
      tooltipContext={{ mode: "band" }}
    >
      <Layer type="svg">
        <Axis
          placement="left"
          grid={{ stroke: ink.hairline }}
          ticks={[0, 0.25, 0.5, 0.75, 1]}
          format={(share: number) => `${String(share * 100)}%`}
        />
        {#each marks as mark (mark.name)}
          <Bar data={mark} fill={mark.hex} />
        {/each}
        <Axis placement="bottom" rule={{ stroke: ink.primary }} />
      </Layer>
      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Mark })}
          {@render tip(data)}
        {/snippet}
      </Tooltip.Root>
    </Chart>
  </div>
  <table class="w-full border-collapse text-sm tabular-nums" data-standings>
    <thead>
      <tr class="border-b border-hairline text-left">
        <th class="w-8 py-1.5"><span class="sr-only">Colour</span></th>
        {#each MEASURES as { key, name } (key)}
          <th class="w-1/2 py-1.5 pl-2 font-normal" scope="col">{name}, ΔE</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each standings as standing (standing.name)}
        <tr>
          <th class="p-0 font-normal" scope="row">
            <span
              class="block h-6 leading-6"
              style:background={standing.hex}
              style:color={labelInk(standing.hex)}>{standing.name}</span
            >
          </th>
          {#each MEASURES as { key } (key)}
            {@const average = mean(standings.map((s) => s[key]))}
            {@const least = standing[key] === Math.min(...standings.map((s) => s[key]))}
            <td class="p-0 pl-2">
              <span class="flex items-center gap-2">
                <span class="relative h-6 grow">
                  <span
                    class="absolute top-1.5 left-0 h-3"
                    style:background={standing.hex}
                    style:width="{(standing[key] / longest) * 100}%"
                  ></span>
                  <span
                    class="absolute inset-y-0 w-px bg-ink"
                    style:left="{(average / longest) * 100}%"
                  ></span>
                </span>
                <span
                  class={["w-10 px-1 text-right", least && "bg-ink font-semibold"]}
                  style:color={least ? labelInk(palette.ink) : undefined}
                  >{standing[key].toFixed(1)}</span
                >
              </span>
            </td>
          {/each}
        </tr>
      {/each}
      <tr class="border-y border-hairline">
        <th class="py-1.5 text-left font-normal" scope="row">Average</th>
        {#each MEASURES as { key } (key)}
          <td class="py-1.5 pr-1 text-right">
            <strong>{mean(standings.map((s) => s[key])).toFixed(1)}</strong>
          </td>
        {/each}
      </tr>
      <tr class="border-b border-hairline">
        <th class="py-1.5 text-left font-normal" scope="row" colspan="2">
          Average lightness difference
        </th>
        <td class="py-1.5 pr-1 text-right">
          ΔL <strong>{mean(pairs.map((p) => p.lightness)).toFixed(1)}</strong>
        </td>
      </tr>
      {#if worst}
        <tr class="border-b border-hairline">
          <th class="py-1.5 text-left font-normal" scope="row" colspan="2">
            <span class="flex items-center gap-2">
              Closest two: {worst.a.name} and {worst.b.name}
              <span class="flex" aria-hidden="true">
                <span class="h-5 w-7" style:background={worst.a.hex}></span>
                <span class="h-5 w-7" style:background={worst.b.hex}></span>
              </span>
            </span>
          </th>
          <td class="py-1.5 pr-1 text-right whitespace-nowrap">
            ΔE <strong>{worst.distance.toFixed(1)}</strong>, ΔL
            <strong>{worst.lightness.toFixed(1)}</strong>
          </td>
        </tr>
      {/if}
    </tbody>
  </table>
</article>
