<script lang="ts">
  import { Axis, Chart, Grid, Layer, Points, Tooltip } from "layerchart";
  import { plotly } from "../../palette";

  interface Point {
    id: string;
    title: string;
    frequency: string;
    popularity: number;
    spanYears: number;
    updatedDays: number;
  }
  let {
    points,
    x,
    xLabel,
    frequencies,
  }: {
    points: Point[];
    x: "spanYears" | "updatedDays";
    xLabel: string;
    frequencies: readonly string[];
  } = $props();

  // Both x fields are heavily skewed, so the axis is capped where nearly all points live.
  const cap = $derived(x === "spanYears" ? 150 : 1000);
  const shown = $derived(points.filter((p) => p[x] <= cap));
  const present = $derived(frequencies.filter((f) => points.some((p) => p.frequency === f)));
</script>

<figure class="m-0">
  <figcaption class="mb-1 text-sm">
    Popularity by {xLabel}
    <span class="ml-3 text-xs opacity-70">
      axis capped at {cap}{points.length - shown.length > 0
        ? `; ${String(points.length - shown.length)} beyond not shown`
        : ""}
    </span>
  </figcaption>
  <div class="mb-1 flex flex-wrap gap-x-3 text-xs">
    {#each present as f (f)}
      <span class="inline-flex items-center gap-1">
        <span
          class="inline-block size-2.5 rounded-full"
          style:background={plotly.categorical[frequencies.indexOf(f)]}
        ></span>
        {f}
      </span>
    {/each}
  </div>
  {#if points.length === 0}
    <p class="text-sm opacity-70">No matching series.</p>
  {:else}
    <div class="h-[320px]">
      <Chart
        data={shown}
        {x}
        y="popularity"
        c="frequency"
        cDomain={[...frequencies]}
        cRange={plotly.categorical}
        xDomain={[0, cap]}
        yDomain={[0, 100]}
        padding={{ left: 40, bottom: 40, top: 8, right: 12 }}
        tooltipContext={{ mode: "quadtree" }}
      >
        <Layer type="svg">
          <Grid x y />
          <Axis placement="left" label="Popularity" />
          <Axis placement="bottom" label={xLabel} />
          <Points r={2.5} fillOpacity={0.5} />
        </Layer>
        <Tooltip.Root>
          {#snippet children({ data }: { data: Point })}
            <Tooltip.Header>{data.id}</Tooltip.Header>
            <Tooltip.List>
              <Tooltip.Item label="Title" value={data.title} />
              <Tooltip.Item label={xLabel} value={Math.round(data[x]).toLocaleString()} />
              <Tooltip.Item label="Popularity" value={data.popularity} />
            </Tooltip.List>
          {/snippet}
        </Tooltip.Root>
      </Chart>
    </div>
  {/if}
</figure>
