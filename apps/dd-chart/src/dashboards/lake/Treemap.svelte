<script lang="ts">
  import { stratify, type HierarchyRectangularNode } from "d3-hierarchy";
  import { SvelteMap } from "svelte/reactivity";
  import { Chart, Svg } from "layerchart";
  import { Treemap } from "layerchart/hierarchy";
  import { plotly } from "../../palette";
  import { formatBytes, type TableStat } from "./lake";

  let { tables }: { tables: readonly TableStat[] } = $props();

  interface Tile {
    id: string;
    parent: string;
    name: string;
    bytes: number;
    color: string;
  }

  // One node per path prefix, lake -> layer -> source -> dataset -> table; only tables carry bytes.
  const root = $derived.by(() => {
    const nodes = new SvelteMap<string, Tile>([
      ["lake", { id: "lake", parent: "", name: "lake", bytes: 0, color: "" }],
    ]);
    for (const t of tables) {
      const path = ["lake", ...t.schema.split("."), t.table];
      path.forEach((name, i) => {
        const id = path.slice(0, i + 1).join("/");
        const leaf = i === path.length - 1;
        nodes.set(id, {
          id,
          parent: path.slice(0, i).join("/"),
          name,
          bytes: leaf ? t.bytes : 0,
          color: leaf ? t.color : "",
        });
      });
    }
    return stratify<Tile>()
      .id((n) => n.id)
      .parentId((n) => n.parent)([...nodes.values()])
      .sum((n) => n.bytes)
      .sort((a, b) => (b.value ?? 0) - (a.value ?? 0));
  });
</script>

<div class="h-[520px]">
  <Chart>
    <Svg>
      <Treemap hierarchy={root} tile="squarify">
        {#snippet children({ nodes }: { nodes: HierarchyRectangularNode<Tile>[] })}
          <!-- Tiles abut with no padding; structure is conveyed by strokes, drawn after the fills. -->
          {#each nodes.filter((n) => !n.children) as n (n.data.id)}
            {@const w = n.x1 - n.x0}
            {@const h = n.y1 - n.y0}
            <g transform="translate({n.x0},{n.y0})">
              <title>{n.data.id.slice(5)} ({formatBytes(n.value ?? 0)})</title>
              <rect
                width={w}
                height={h}
                fill={n.data.color}
                stroke="currentColor"
                stroke-opacity="0.25"
              />
              {#if w > n.data.name.length * 6.5 + 6 && h > 16}
                <text
                  x="3"
                  y={h - 4}
                  font-size="11"
                  fill="currentColor"
                  stroke={plotly.diverging[5]}
                  stroke-width="2.5"
                  paint-order="stroke"
                >
                  {n.data.name}
                </text>
              {/if}
            </g>
          {/each}
          {#each nodes.filter((n) => n.children && n.depth > 0) as n (n.data.id)}
            {@const w = n.x1 - n.x0}
            {@const h = n.y1 - n.y0}
            {@const ty = 11 + (n.depth - 1) * 12}
            <g transform="translate({n.x0},{n.y0})" pointer-events="none">
              <rect
                width={w}
                height={h}
                fill="none"
                stroke="currentColor"
                stroke-opacity="0.7"
                stroke-width={Math.max(1, 3 - n.depth * 0.5)}
              />
              {#if w > n.data.name.length * 7 + 6 && h > ty + 20}
                <text
                  x="3"
                  y={ty}
                  font-size="11"
                  font-weight="600"
                  fill="currentColor"
                  stroke={plotly.diverging[5]}
                  stroke-width="3"
                  paint-order="stroke"
                >
                  {n.data.name}
                </text>
              {/if}
            </g>
          {/each}
        {/snippet}
      </Treemap>
    </Svg>
  </Chart>
</div>
