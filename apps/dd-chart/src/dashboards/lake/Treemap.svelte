<script lang="ts">
  import { stratify, type HierarchyRectangularNode } from "d3-hierarchy";
  import { SvelteMap } from "svelte/reactivity";
  import { Chart, Svg } from "layerchart";
  import { Treemap } from "layerchart/hierarchy";
  import { plotly } from "../../palette";
  import type { TableStat } from "./lake";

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

  const size = (bytes: number) =>
    bytes >= 1e9
      ? `${(bytes / 1e9).toFixed(2)} GB`
      : bytes >= 1e6
        ? `${(bytes / 1e6).toFixed(1)} MB`
        : `${(bytes / 1e3).toFixed(1)} KB`;
</script>

<div class="h-[520px]">
  <Chart>
    <Svg>
      <Treemap
        hierarchy={root}
        tile="squarify"
        paddingInner={1}
        paddingOuter={2}
        paddingTop={(n) => (n.depth === 0 || n.depth === 4 ? 2 : 14)}
      >
        {#snippet children({ nodes }: { nodes: HierarchyRectangularNode<Tile>[] })}
          {#each nodes as n (n.data.id)}
            {@const w = n.x1 - n.x0}
            {@const h = n.y1 - n.y0}
            {@const v = n.value ?? 0}
            <g transform="translate({n.x0},{n.y0})">
              <title>{n.data.id.slice(5)} ({size(v)})</title>
              {#if n.depth === 4}
                <rect width={w} height={h} fill={n.data.color} />
                {#if w > n.data.name.length * 6.5 + 6 && h > 16}
                  <text
                    x="3"
                    y="12"
                    font-size="11"
                    fill="currentColor"
                    stroke={plotly.diverging[5]}
                    stroke-width="2.5"
                    paint-order="stroke"
                  >
                    {n.data.name}
                  </text>
                {/if}
              {:else if n.depth > 0}
                <rect
                  width={w}
                  height={h}
                  fill="none"
                  stroke="currentColor"
                  stroke-opacity="0.35"
                />
                {#if w > n.data.name.length * 7 + 6 && h > 16}
                  <text x="3" y="11" font-size="11" font-weight="600" fill="currentColor">
                    {n.data.name}
                  </text>
                {/if}
              {/if}
            </g>
          {/each}
        {/snippet}
      </Treemap>
    </Svg>
  </Chart>
</div>
