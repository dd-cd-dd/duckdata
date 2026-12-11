<script lang="ts">
  import { Axis, Chart, Svg, dodge } from "layerchart";
  import { scaleLog } from "d3-scale";
  import Legend from "./Legend.svelte";
  import { decades, formatBytes } from "./lake";
  import type { FileStat } from "./files";

  let { files }: { files: readonly FileStat[] } = $props();

  // Thousands of files pile up at the compaction target size, so the swarm is packed at a fixed
  // radius and the chart grows to fit it rather than clipping or shrinking the bees to specks.
  const R = 1.5;
  const padding = { left: 16, right: 16, top: 8, bottom: 40 } as const;
  let width = $state(0);
  const domain = $derived<[number, number]>([
    Math.min(...files.map((f) => f.bytes)) / 1.2,
    Math.max(...files.map((f) => f.bytes)) * 1.2,
  ]);
  const swarm = $derived.by(() => {
    const x = scaleLog()
      .domain(domain)
      .range([0, Math.max(0, width - padding.left - padding.right)]);
    return dodge(
      files.map((file, index) => ({ x: x(file.bytes), rx: R, ry: R, data: file, index })),
      { axis: "y", anchor: "middle", padding: 0.2, baseline: 0 },
    );
  });
  const half = $derived(Math.max(R, ...swarm.map((b) => Math.abs(b.y) + R)));
  const ticks = $derived(decades(...domain).filter((t) => t >= domain[0] && t <= domain[1]));
</script>

<Legend items={files} note="{files.length.toLocaleString()} files" />

<div bind:clientWidth={width} style:height="{2 * half + padding.top + padding.bottom}px">
  <Chart xScale={scaleLog()} xDomain={domain} {padding}>
    <Svg>
      <Axis placement="bottom" grid rule label="File size (log)" {ticks} format={formatBytes} />
      {#each swarm as { x, y, data: file } (file.id)}
        <circle
          cx={x}
          cy={half + y}
          r={R}
          fill={file.layer === "data" ? file.color : "none"}
          fill-opacity={0.8}
          stroke={file.color}
          stroke-width={0.75}
        >
          <title>
            {file.schema}.{file.table}: {formatBytes(file.bytes)}, {file.rows.toLocaleString()} rows
          </title>
        </circle>
      {/each}
    </Svg>
  </Chart>
</div>
