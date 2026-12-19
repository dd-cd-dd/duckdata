<script lang="ts">
  import { scaleBand } from "d3-scale";
  import { Axis, Chart, Svg, Tooltip, Violin } from "layerchart";
  import { palette } from "../../palette/palette.svelte";
  import { TIP } from "../../palette/tooltip";
  import type { Occupation } from "./data";

  let { occupations, height }: { occupations: readonly Occupation[]; height: number } = $props();

  const LEFT = 44;
  const dollars = (v: number) => `$${Math.round(v).toLocaleString("en-US")}`;
  const violins = $derived(
    occupations.map(({ name, slot, wages }) => {
      const mean = wages.reduce((sum, w) => sum + w, 0) / wages.length;
      const sd = Math.sqrt(wages.reduce((sum, w) => sum + (w - mean) ** 2, 0) / (wages.length - 1));
      // Between the two nearest metros, as the box and median Violin draws are.
      const at = (q: number) => {
        const place = q * (wages.length - 1);
        const below = wages[Math.floor(place)] ?? mean;
        return below + (place % 1) * ((wages[Math.ceil(place)] ?? mean) - below);
      };
      return {
        name,
        slot,
        wages,
        low: at(0),
        high: at(1),
        median: at(0.5),
        middle: `${dollars(at(0.25))} to ${dollars(at(0.75))}`,
        // Silverman's rule for the Epanechnikov kernel Violin uses (its own default is the Gaussian's).
        bandwidth: 2.34 * sd * wages.length ** -0.2,
      };
    }),
  );
  type Shape = (typeof violins)[number];
</script>

<div class="font-chart">
  <div style:height="{height}px">
    <Chart
      data={violins}
      x="name"
      xScale={scaleBand().paddingInner(0.1)}
      yDomain={[Math.min(...violins.map((v) => v.low)), Math.max(...violins.map((v) => v.high))]}
      yNice
      y="median"
      padding={{ left: LEFT, top: 8, bottom: 4 }}
      tooltipContext={{ mode: "band" }}
    >
      <Svg>
        <Axis placement="left" grid ticks={6} format={(v: number) => `$${String(v / 1000)}k`} />
        {#each violins as violin (violin.name)}
          <Violin
            data={violin}
            values="wages"
            bandwidth={violin.bandwidth}
            fill={palette.colors[violin.slot]}
            fillOpacity={1}
            stroke={palette.ink}
            box
            median
          />
        {/each}
      </Svg>
      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: Shape })}
          <Tooltip.Header>{data.name}</Tooltip.Header>
          <Tooltip.List>
            <Tooltip.Item label="Median metro" value={dollars(data.median)} valueAlign="right" />
            <Tooltip.Item label="Middle half" value={data.middle} valueAlign="right" />
            <Tooltip.Item label="Metros" value={data.wages.length} valueAlign="right" />
          </Tooltip.List>
        {/snippet}
      </Tooltip.Root>
    </Chart>
  </div>
  <!-- HTML, so that long names wrap under their violin. -->
  <ul class="flex text-center text-[10px] leading-tight sm:text-xs" style:padding-left="{LEFT}px">
    {#each violins as { name } (name)}
      <li class="min-w-0 flex-1 px-0.5">{name}</li>
    {/each}
  </ul>
</div>
