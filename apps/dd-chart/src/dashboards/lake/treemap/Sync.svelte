<script lang="ts">
  import { untrack } from "svelte";
  import type { HierarchyRectangularNode } from "d3-hierarchy";
  import { getChartContext } from "layerchart";
  import type { Pointed, Tile } from "./model";

  // A list row pointed at or focused shows the map's tooltip, anchored at its node's centre (kept
  // inside the chart), so a table too small to see still shows its metadata.
  let {
    node,
    width,
    height,
  }: {
    node: HierarchyRectangularNode<Tile> | undefined;
    width: number;
    height: number;
  } = $props();

  const context = getChartContext();
  let shown = false;

  $effect(() => {
    const at = node;
    const [w, h] = [width, height];
    untrack(() => {
      if (at) {
        const x = Math.min(Math.max((at.x0 + at.x1) / 2, 0), w);
        const y = Math.min(Math.max((at.y0 + at.y1) / 2, 0), h);
        context.tooltip.show({
          data: { node: at, keyboard: false } satisfies Pointed,
          point: { x, y },
        });
        shown = true;
      } else if (shown) {
        context.tooltip.hide();
        shown = false;
      }
    });
  });
</script>
