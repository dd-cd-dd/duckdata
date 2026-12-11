<script lang="ts">
  import { Axis, Chart, Circle, Line, Svg, Text } from "layerchart";
  import { scaleLog, scaleSqrt } from "d3-scale";
  import Legend from "./Legend.svelte";
  import { decades, formatBytes, type TableRatio } from "./lake";

  let { tables }: { tables: readonly TableRatio[] } = $props();

  // Both axes share one decade-aligned domain, so y = x is the 1× diagonal and every k× guide is parallel to it.
  const ticks = $derived(
    decades(
      Math.min(...tables.flatMap((t) => [t.compressed, t.uncompressed])),
      Math.max(...tables.flatMap((t) => [t.compressed, t.uncompressed])),
    ),
  );
  const lo = $derived(ticks[0] ?? 1);
  const hi = $derived(ticks.at(-1) ?? 10);
  const ratios = [1, 2, 5, 10] as const;
  const outliers = $derived(tables.toSorted((a, b) => b.ratio - a.ratio).slice(0, 4));
  // Largest first so small bubbles are drawn on top of big ones.
  const bySize = $derived(tables.toSorted((a, b) => b.rows - a.rows));
  const maxRows = $derived(Math.max(...tables.map((t) => t.rows)));
</script>

<Legend items={tables} />

<div class="h-[460px]">
  <Chart
    data={bySize}
    x="compressed"
    y="uncompressed"
    r="rows"
    xScale={scaleLog()}
    yScale={scaleLog()}
    rScale={scaleSqrt()}
    xDomain={[lo, hi]}
    yDomain={[lo, hi]}
    rDomain={[0, maxRows]}
    rRange={[2, 28]}
    padding={{ left: 64, bottom: 48, top: 8, right: 16 }}
  >
    <Svg>
      <Axis
        placement="bottom"
        grid
        rule
        label="Compressed bytes (log)"
        {ticks}
        format={formatBytes}
      />
      <Axis
        placement="left"
        grid
        rule
        label="Uncompressed bytes (log)"
        {ticks}
        format={formatBytes}
      />
      <Line
        data={[...ratios]}
        x1={() => lo}
        y1={(k: number) => k * lo}
        x2={(k: number) => hi / k}
        y2={() => hi}
        stroke="currentColor"
        strokeWidth={(k: number) => (k === 1 ? 1.5 : 1)}
        opacity={0.35}
      />
      <Text
        data={[...ratios]}
        x={(k: number) => hi / k}
        y={() => hi}
        value={(k: number) => `${String(k)}×`}
        dx={-4}
        dy={12}
        textAnchor="end"
        class="fill-current text-xs opacity-60"
      />
      <Circle
        data={bySize}
        cx="compressed"
        cy="uncompressed"
        r="rows"
        fill={(t: TableRatio) => (t.layer === "data" ? t.color : "none")}
        fillOpacity={0.8}
        stroke={(t: TableRatio) => t.color}
        strokeWidth={1.5}
      />
      <Text
        data={outliers}
        x="compressed"
        y="uncompressed"
        value={(t: TableRatio) => `${t.schema}.${t.table}`}
        dy={-14}
        textAnchor="middle"
        class="text-xs"
      />
    </Svg>
  </Chart>
</div>
