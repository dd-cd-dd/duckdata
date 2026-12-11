<script lang="ts">
  import { Axis, Cell, Chart, Layer, Tooltip } from "layerchart";
  import { plotly } from "../../palette";

  interface HeatCell {
    x: string;
    y: string;
    n: number;
  }
  let {
    heat,
    xLabel,
    yLabel,
    onpick,
  }: {
    heat: { cells: HeatCell[]; x: string[]; y: string[] };
    xLabel: string;
    yLabel: string;
    onpick?: (x: string, y: string) => void;
  } = $props();

  const maxLog = $derived(Math.log1p(Math.max(...heat.cells.map((c) => c.n))));
  const fill = (c: HeatCell) =>
    plotly.sequential[Math.round((Math.log1p(c.n) / maxLog) * 9)] ?? plotly.sequential[0];
  const clip = (v: string) => (v.length > 32 ? `${v.slice(0, 31)}…` : v);
  const ramp = `linear-gradient(to right, ${plotly.sequential.join(", ")})`;
</script>

<figure class="m-0">
  <figcaption class="mb-1 text-sm">
    {yLabel} by {xLabel}
    <span class="ml-3 inline-flex items-center gap-1 text-xs opacity-70">
      fewer <span class="inline-block h-2 w-24" style:background={ramp}></span> more (log scale)
    </span>
  </figcaption>
  {#if heat.cells.length === 0}
    <p class="text-sm opacity-70">No matching series.</p>
  {:else}
    <div style:height="{heat.y.length * 26 + 60}px">
      <Chart
        data={heat.cells}
        x="x"
        y="y"
        xDomain={heat.x}
        yDomain={heat.y}
        padding={{ left: 210, bottom: 36, top: 4, right: 8 }}
        tooltipContext={{
          mode: "band",
          onclick: (_: MouseEvent, { data }: { data: HeatCell }) => onpick?.(data.x, data.y),
        }}
      >
        <Layer type="svg">
          <Axis placement="left" format={clip} />
          <Axis placement="bottom" />
          <Cell x="x" y="y" {fill} />
        </Layer>
        <Tooltip.Root>
          {#snippet children({ data }: { data: HeatCell })}
            <Tooltip.Header>{data.y}</Tooltip.Header>
            <Tooltip.List>
              <Tooltip.Item label={xLabel} value={data.x} />
              <Tooltip.Item label="Series" value={data.n.toLocaleString()} />
            </Tooltip.List>
          {/snippet}
        </Tooltip.Root>
      </Chart>
    </div>
  {/if}
</figure>
