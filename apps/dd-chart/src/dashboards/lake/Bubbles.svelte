<script lang="ts">
  import { Axis, Chart, Circle, Svg, Text } from "layerchart";
  import { scaleLinear, scaleLog, scaleSqrt } from "d3-scale";

  let {
    tables,
  }: {
    tables: readonly {
      schema: string;
      layer: string;
      dataset: string;
      table: string;
      rows: number;
      bytes: number;
      ratio: number;
      color: string;
    }[];
  } = $props();

  const byteTicks = new Map([
    [1e3, "1 KB"],
    [1e4, "10 KB"],
    [1e5, "100 KB"],
    [1e6, "1 MB"],
    [1e7, "10 MB"],
    [1e8, "100 MB"],
    [1e9, "1 GB"],
    [1e10, "10 GB"],
  ]);
  const datasets = $derived(
    [...new Map(tables.map((t) => [t.dataset, t.color]))].sort(([a], [b]) => a.localeCompare(b)),
  );
  const outliers = $derived(tables.toSorted((a, b) => b.ratio - a.ratio).slice(0, 4));
</script>

<div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
  {#each datasets as [dataset, color] (dataset)}
    <span class="flex items-center gap-1">
      <svg width="12" height="12"><circle cx="6" cy="6" r="5" fill={color} /></svg>
      {dataset}
    </span>
  {/each}
  <span class="flex items-center gap-1">
    <svg width="12" height="12"><circle cx="6" cy="6" r="5" fill="currentColor" /></svg>
    data layer
  </span>
  <span class="flex items-center gap-1">
    <svg width="12" height="12">
      <circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5" />
    </svg>
    raw layer
  </span>
</div>

<div class="h-[460px]">
  <Chart
    data={tables}
    x="bytes"
    y="ratio"
    r="rows"
    xScale={scaleLog()}
    yScale={scaleLinear()}
    rScale={scaleSqrt()}
    xDomain={[1e3, 3e10]}
    yDomain={[1, 14]}
    rRange={[3, 26]}
    padding={{ left: 48, bottom: 48, top: 8, right: 16 }}
  >
    <Svg>
      <Axis
        placement="bottom"
        grid
        rule
        label="On-disk bytes (log)"
        ticks={[...byteTicks.keys()]}
        format={(bytes: number) => byteTicks.get(bytes) ?? ""}
      />
      <Axis
        placement="left"
        grid
        rule
        label="Compression ratio"
        format={(ratio: number) => `${String(ratio)}×`}
      />
      <Circle
        data={[...tables]}
        cx="bytes"
        cy="ratio"
        r="rows"
        fill={(t: (typeof tables)[number]) => (t.layer === "data" ? t.color : "none")}
        fillOpacity={0.8}
        stroke={(t: (typeof tables)[number]) => t.color}
        strokeWidth={1.5}
      />
      <Text
        data={outliers}
        x="bytes"
        y="ratio"
        value={(t: (typeof tables)[number]) => `${t.schema}.${t.table}`}
        dy={-14}
        textAnchor="middle"
        class="text-xs"
      />
    </Svg>
  </Chart>
</div>
