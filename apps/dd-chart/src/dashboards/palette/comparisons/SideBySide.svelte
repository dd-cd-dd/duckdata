<script lang="ts">
  import { scaleBand } from "d3-scale";
  import { Axis, Bar, Chart, Circle, Layer, Text, Tooltip } from "layerchart";
  import { averageDistance } from "../colour";
  import { palette } from "../palette.svelte";
  import { HIGH, RADIUS, WIDE, type Layout } from "./layout";
  import { closest, named, pairsOf, type Named } from "./pairs";

  // The first colours of the palette as bubbles, as bars and in three numbers.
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
  const average = $derived(averageDistance(marks.map((m) => m.hex)));
  const averageLightness = $derived(pairs.reduce((sum, p) => sum + p.lightness, 0) / pairs.length);

  const TIP = { container: "bg-(--page)! text-(--ink) border border-(--rule)" } as const;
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

<article class="min-w-0 space-y-3" data-count={count}>
  <h3 class="font-semibold">{count} colours</h3>
  <div class="border-b border-l border-(--rule)" style:aspect-ratio="{WIDE} / {HIGH}">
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
          grid={{ stroke: "var(--rule)" }}
          ticks={[0, 0.25, 0.5, 0.75, 1]}
          format={(share: number) => `${String(share * 100)}%`}
        />
        {#each marks as mark (mark.name)}
          <Bar data={mark} fill={mark.hex} />
        {/each}
        <Axis placement="bottom" rule={{ stroke: "var(--ink)" }} />
      </Layer>
      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Mark })}
          {@render tip(data)}
        {/snippet}
      </Tooltip.Root>
    </Chart>
  </div>
  <table class="w-full border-collapse text-sm tabular-nums">
    <tbody>
      <tr class="border-y border-(--rule)">
        <th class="py-1.5 text-left font-normal" scope="row">Average distance</th>
        <td class="py-1.5 text-right">ΔE <strong>{average.toFixed(1)}</strong></td>
      </tr>
      <tr class="border-b border-(--rule)">
        <th class="py-1.5 text-left font-normal" scope="row">Average lightness difference</th>
        <td class="py-1.5 text-right">ΔL <strong>{averageLightness.toFixed(1)}</strong></td>
      </tr>
      {#if worst}
        <tr class="border-b border-(--rule)">
          <th class="py-1.5 text-left font-normal" scope="row">
            <span class="flex items-center gap-2">
              Closest two: {worst.a.name} and {worst.b.name}
              <span class="flex" aria-hidden="true">
                <span class="h-5 w-7" style:background={worst.a.hex}></span>
                <span class="h-5 w-7" style:background={worst.b.hex}></span>
              </span>
            </span>
          </th>
          <td class="py-1.5 text-right whitespace-nowrap">
            ΔE <strong>{worst.distance.toFixed(1)}</strong>, ΔL
            <strong>{worst.lightness.toFixed(1)}</strong>
          </td>
        </tr>
      {/if}
    </tbody>
  </table>
</article>
