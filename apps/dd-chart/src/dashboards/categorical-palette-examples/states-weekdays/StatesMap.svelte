<script lang="ts">
  import { geoAlbersUsa, geoPath } from "d3-geo";
  import { Chart, Svg, Tooltip } from "layerchart";
  import { GeoPath } from "layerchart/geo";
  import { ink, labelInk } from "../../../palette";
  import { palette } from "../../palette/palette.svelte";
  import { TIP } from "../../palette/tooltip";
  import { REMAINDERS, type State } from "./load";

  let { states }: { states: readonly State[] } = $props();

  const dollars = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });
  const missing = $derived(states.filter((s) => !s.salary.published));
  /** Centroids that fall on a border, moved by this share of the state's width. */
  const NUDGE: ReadonlyMap<string, number> = new Map([
    ["FL", 0.14],
    ["LA", -0.14],
  ]);
  /** A state without a salary is blank: white under dark ink, black under light. */
  const fill = ({ salary }: State) =>
    (salary.published ? palette.colors[salary.remainder] : undefined) ?? labelInk(palette.ink);
</script>

<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-sm">
  {#each REMAINDERS as r (r)}
    <li class="flex items-center gap-1.5">
      <span class="size-3 rounded-sm" style:background={palette.colors[r]}></span>
      {r}
      <span class="tabular-nums"
        >({states.filter((s) => s.salary.published && s.salary.remainder === r).length})</span
      >
    </li>
  {/each}
  {#if missing.length > 0}
    <li class="flex items-center gap-1.5">
      <span class="size-3 rounded-sm" style:background={labelInk(palette.ink)}></span>
      Not published ({missing.map((s) => s.name).join(", ")})
    </li>
  {/if}
</ul>
<div
  class="font-chart aspect-[1015/594]"
  role="img"
  aria-label="Map of US states in five colours by software developers' median salary modulo five"
>
  <Chart
    data={[...states]}
    geo={{
      projection: geoAlbersUsa,
      fitGeojson: { type: "FeatureCollection", features: states.map((s) => s.shape) },
    }}
    padding={2}
    tooltipContext={{ mode: "manual" }}
  >
    {#snippet children({ context })}
      {@const hovered = states.find((s) => s === context.tooltip.data)}
      {@const path = geoPath(context.geo.projection)}
      <Svg>
        {#each states as state (state.fips)}
          <GeoPath
            geojson={state.shape}
            fill={fill(state)}
            stroke={ink.surface}
            strokeWidth={0.75}
            onpointermove={(e: PointerEvent) => {
              context.tooltip.show(e, state);
            }}
            onpointerleave={() => {
              context.tooltip.hide();
            }}
          />
        {/each}
        {#if hovered}
          <GeoPath
            geojson={hovered.shape}
            fill="none"
            stroke={ink.primary}
            strokeWidth={2}
            pointer-events="none"
          />
        {/if}
        {#each states as state (state.fips)}
          {@const { abbr, mainland } = state}
          {@const [[left, top], [right, bottom]] = path.bounds(mainland)}
          <!-- Only where two 11 px letters fit; the tooltip names the rest. -->
          {#if right - left > 30 && bottom - top > 22}
            {@const [x, y] = path.centroid(mainland)}
            <text
              x={x + (NUDGE.get(abbr) ?? 0) * (right - left)}
              {y}
              dy="0.35em"
              text-anchor="middle"
              font-size="11"
              fill={labelInk(fill(state))}
              pointer-events="none">{abbr}</text
            >
          {/if}
        {/each}
      </Svg>
      <Tooltip.Root classes={TIP}>
        {#snippet children({ data }: { data: State })}
          <Tooltip.Header>{data.name}</Tooltip.Header>
          <Tooltip.List>
            {#if data.salary.published}
              <Tooltip.Item label="Median salary" value={dollars.format(data.salary.usd)} />
              <Tooltip.Item
                label="Remainder"
                value={String(data.salary.remainder)}
                color={fill(data)}
              />
            {:else}
              <Tooltip.Item label="Median salary" value="not published" />
            {/if}
          </Tooltip.List>
        {/snippet}
      </Tooltip.Root>
    {/snippet}
  </Chart>
</div>
