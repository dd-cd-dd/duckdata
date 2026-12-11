<script lang="ts">
  import { Chart, Layer, Legend, Tooltip } from "layerchart";
  import { GeoPath } from "layerchart/geo";
  import { geoAlbersUsa } from "d3-geo";
  import { scaleQuantile, scaleQuantize } from "d3-scale";
  import { feature } from "topojson-client";
  import type { Feature, FeatureCollection, Geometry } from "geojson";
  import type { GeometryCollection, Topology } from "topojson-specification";
  import atlas from "us-atlas/states-10m.json";
  import { plotly, plotlyGeo } from "../../palette";

  type States = Topology<{ states: GeometryCollection<{ name: string }> }>;
  type State = Feature<Geometry, { name: string }>;

  let { values, measure }: { values: Map<string, number>; measure: "wage" | "employment" | "lq" } =
    $props();

  function isStates(x: unknown): x is States {
    return typeof x === "object" && x !== null && "type" in x && x.type === "Topology";
  }

  const topo: unknown = atlas;
  const states: State[] = isStates(topo)
    ? feature(topo, topo.objects.states).features.filter((f) => String(f.id) < "60")
    : [];
  const fitGeojson: FeatureCollection<Geometry, { name: string }> = {
    type: "FeatureCollection",
    features: states,
  };

  const present = $derived([...values.values()]);
  // lq is binned on log2 so 0.5 and 2 mirror around 1; the other measures are binned on raw values.
  const scale = $derived.by(() => {
    if (measure === "lq") return scaleQuantize<string>([-2, 2], [...plotly.diverging]);
    if (measure === "employment") return scaleQuantile<string>(present, [...plotly.sequential]);
    return scaleQuantize<string>(
      [Math.min(...present), Math.max(...present)],
      [...plotly.sequential],
    );
  });
  const usd = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });
  const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const format = $derived((v: number) =>
    measure === "wage" ? usd.format(v) : measure === "employment" ? int.format(v) : v.toFixed(2),
  );
  const fill = (v: number | undefined) =>
    v === undefined ? plotlyGeo.land : scale(measure === "lq" ? Math.log2(v) : v);
  const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
  const tickFormat = $derived((t: number) =>
    measure === "lq"
      ? (2 ** t).toFixed(2)
      : measure === "wage"
        ? `$${compact.format(t)}`
        : compact.format(t),
  );
</script>

<div class="flex h-full flex-col gap-2">
  <div class="min-h-0 flex-1">
    <Chart geo={{ projection: geoAlbersUsa, fitGeojson }}>
      <Layer type="svg">
        {#each states as state (state.id)}
          <GeoPath
            geojson={state}
            fill={fill(values.get(String(state.id)))}
            stroke={plotlyGeo.subunit}
            tooltip
          />
        {/each}
      </Layer>
      <Tooltip.Root>
        {#snippet children({ data }: { data: State })}
          {@const v = values.get(String(data.id))}
          <Tooltip.Header value={data.properties.name} />
          <Tooltip.List>
            <Tooltip.Item label="Value" value={v === undefined ? "no data" : format(v)} />
          </Tooltip.List>
        {/snippet}
      </Tooltip.Root>
    </Chart>
  </div>
  {#if present.length > 0}
    <Legend {scale} {tickFormat} width={480} />
  {/if}
</div>
