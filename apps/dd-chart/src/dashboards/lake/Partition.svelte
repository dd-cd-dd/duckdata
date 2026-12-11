<script lang="ts">
  import { stratify, type HierarchyRectangularNode } from "d3-hierarchy";
  import { SvelteMap } from "svelte/reactivity";
  import { Chart, Svg } from "layerchart";
  import { Partition } from "layerchart/hierarchy";
  import { plotly } from "../../palette";
  import type { TableStat } from "./lake";
  import type { ColumnInfo } from "./schema";

  let { tables, columns }: { tables: readonly TableStat[]; columns: readonly ColumnInfo[] } =
    $props();

  interface Cell {
    id: string;
    parent: string;
    name: string;
    kind: "group" | "table" | "column";
    type: string;
    color: string;
  }

  const HEIGHT = 640;
  let width = $state(0);
  let focusId = $state("lake");

  // lake -> layer -> (sub)schemas -> table -> column -> nested columns; each leaf column counts 1.
  const root = $derived.by(() => {
    const colors = new Map(tables.map((t) => [`${t.schema}\u0000${t.table}`, t.color]));
    const cells = new SvelteMap<string, Cell>([
      ["lake", { id: "lake", parent: "", name: "lake", kind: "group", type: "", color: "" }],
    ]);
    const byTable = new SvelteMap<string, ColumnInfo[]>();
    for (const c of columns) {
      const key = `${c.schema}\u0000${c.table}`;
      byTable.set(key, [...(byTable.get(key) ?? []), c]);
    }
    for (const [key, cols] of byTable) {
      const color = colors.get(key);
      const first = cols[0];
      if (color === undefined || first === undefined) continue;
      const path = ["lake", ...first.schema.split("."), first.table];
      path.forEach((name, i) => {
        const id = path.slice(0, i + 1).join("/");
        cells.set(id, {
          id,
          parent: path.slice(0, i).join("/"),
          name,
          kind: i === path.length - 1 ? "table" : "group",
          type: "",
          color: i === path.length - 1 ? color : "",
        });
      });
      const tableId = path.join("/");
      const byId = new Map(cols.map((c) => [c.id, c]));
      const idOf = (c: ColumnInfo): string => {
        const up = byId.get(c.parent);
        return `${up ? idOf(up) : tableId}/${c.name}`;
      };
      for (const c of cols) {
        const up = byId.get(c.parent);
        cells.set(idOf(c), {
          id: idOf(c),
          parent: up ? idOf(up) : tableId,
          name: c.name,
          kind: "column",
          type: c.type,
          color,
        });
      }
    }
    const parents = new Set([...cells.values()].map((c) => c.parent));
    return stratify<Cell>()
      .id((c) => c.id)
      .parentId((c) => c.parent)([...cells.values()])
      .sum((c) => (c.kind === "column" && !parents.has(c.id) ? 1 : 0));
  });

  const focus = $derived(root.descendants().find((n) => n.data.id === focusId) ?? root);

  const clip = (text: string, px: number) => {
    const max = Math.floor(px / 6.3);
    return max < 3 ? "" : text.length > max ? `${text.slice(0, max - 1)}…` : text;
  };
  const zoom = (n: HierarchyRectangularNode<Cell>) => {
    focusId = (n.children && n.data.id !== focusId ? n : (n.parent ?? n)).data.id;
  };
</script>

<div class="flex flex-wrap items-center gap-1 text-sm">
  {#each focus.ancestors().reverse() as a, i (a.data.id)}
    {#if i > 0}<span class="opacity-50">/</span>{/if}
    <button
      type="button"
      class="rounded px-1 hover:underline disabled:font-semibold disabled:no-underline"
      disabled={a.data.id === focus.data.id}
      onclick={() => {
        focusId = a.data.id;
      }}
    >
      {a.data.name}
    </button>
  {/each}
  <span class="ml-2 opacity-60">{focus.value ?? 0} leaf columns</span>
</div>

<div style:height="{HEIGHT}px" bind:clientWidth={width}>
  <Chart>
    <Svg>
      <Partition hierarchy={root} size={[1, 1]}>
        {#snippet children({ nodes }: { nodes: HierarchyRectangularNode<Cell>[] })}
          {@const f = nodes.find((n) => n.data.id === focus.data.id)}
          {#if f}
            {#each nodes as n (n.data.id)}
              {@const left = ((n.depth - f.depth) / (f.height + 1)) * width}
              {@const w = n.children ? width / (f.height + 1) : width - left}
              {@const top = ((n.x0 - f.x0) / (f.x1 - f.x0)) * HEIGHT}
              {@const h = ((n.x1 - n.x0) / (f.x1 - f.x0)) * HEIGHT}
              {#if n.depth >= f.depth && n.x0 >= f.x0 - 1e-9 && n.x1 <= f.x1 + 1e-9 && h > 0}
                <g
                  transform="translate({left},{top})"
                  role="button"
                  tabindex="0"
                  class="cursor-pointer"
                  onclick={() => {
                    zoom(n);
                  }}
                  onkeydown={(e) => {
                    if (e.key === "Enter") zoom(n);
                  }}
                >
                  <title>
                    {n.data.id.slice(5)}{n.data.type ? `: ${n.data.type}` : ""} ({n.value ?? 0} leaf columns)
                  </title>
                  <rect
                    width={w}
                    height={h}
                    fill={n.data.kind === "group" ? "currentColor" : n.data.color}
                    fill-opacity={n.data.kind === "group"
                      ? 0.08
                      : n.data.kind === "table"
                        ? 0.95
                        : 0.6}
                    stroke={plotly.diverging[5]}
                    stroke-width={h > 3 ? 0.75 : 0}
                  />
                  {#if h > 12}
                    <text
                      x="4"
                      y={Math.min(h / 2 + 4, 14)}
                      font-size="11"
                      font-weight={n.data.kind === "column" ? 400 : 600}
                      fill="currentColor"
                      stroke={n.data.kind === "group" ? "none" : plotly.diverging[5]}
                      stroke-width="2.5"
                      paint-order="stroke"
                    >
                      {clip(
                        n.data.type && !n.children ? `${n.data.name}: ${n.data.type}` : n.data.name,
                        w - 8,
                      )}
                    </text>
                  {/if}
                </g>
              {/if}
            {/each}
          {/if}
        {/snippet}
      </Partition>
    </Svg>
  </Chart>
</div>
