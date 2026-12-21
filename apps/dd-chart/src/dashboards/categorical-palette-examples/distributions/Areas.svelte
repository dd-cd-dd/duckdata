<script lang="ts">
  import { Area, Axis, Chart, Highlight, Svg, Tooltip } from "layerchart";
  import { palette } from "../../palette/palette.svelte";
  import { TIP } from "../../palette/tooltip";
  import type { Sector } from "./data";

  let { sectors, height }: { sectors: readonly Sector[]; height: number } = $props();

  type Band = Sector["band"][number];
  const years = $derived(sectors[0]?.band ?? []);
  const millions = (v: number) => `${(v / 1e6).toFixed(1)}M`;
  const top = $derived(Math.max(...sectors.flatMap((s) => s.band.map((b) => b.y1))));
</script>

<div class="font-chart" style:height="{height}px">
  <Chart
    data={[...years]}
    x="year"
    xDomain={[years[0]?.year ?? 0, years.at(-1)?.year ?? 1]}
    y="y1"
    yDomain={[0, top]}
    yNice
    padding={{ left: 44, right: 12, top: 8, bottom: 24 }}
    tooltipContext={{ mode: "bisect-x" }}
  >
    <Svg>
      <Axis
        placement="left"
        grid
        ticks={6}
        format={(v: number) => (v === 0 ? "0" : `${String(v / 1e6)}M`)}
      />
      <Axis placement="bottom" rule format={(v: number) => String(v)} />
      {#each sectors as sector (sector.name)}
        <Area
          data={[...sector.band]}
          y0={(b: Band) => b.y0}
          y1={(b: Band) => b.y1}
          fill={palette.colors[sector.slot]}
        />
      {/each}
      <Highlight lines={{ stroke: palette.ink }} />
    </Svg>
    <Tooltip.Root classes={TIP}>
      {#snippet children({ data }: { data: Band })}
        <Tooltip.Header>{data.year}</Tooltip.Header>
        <Tooltip.List>
          {#each sectors.toReversed() as { name, slot, band } (name)}
            {@const at = band.find((b) => b.year === data.year)}
            {#if at}
              <Tooltip.Item
                label={name}
                value={millions(at.y1 - at.y0)}
                color={palette.colors[slot]}
                valueAlign="right"
              />
            {/if}
          {/each}
        </Tooltip.List>
      {/snippet}
    </Tooltip.Root>
  </Chart>
</div>
