<script lang="ts">
  import { untrack } from "svelte";
  import type { HierarchyRectangularNode } from "d3-hierarchy";
  import { getChartContext } from "layerchart";
  import type { Pointed, Tile } from "./model";

  // Keeps what lives outside the layout in step with it. A list row pointed at or focused shows the
  // map's tooltip, anchored at its node's centre (kept inside the chart), so a table too small to
  // see still shows its metadata; and the section hears how many tables are too thin to see.
  let {
    node,
    width,
    height,
    hidden,
    onhidden,
  }: {
    node: HierarchyRectangularNode<Tile> | undefined;
    width: number;
    height: number;
    hidden: number;
    onhidden: (count: number) => void;
  } = $props();

  const context = getChartContext();
  let shown = false;

  $effect(() => {
    onhidden(hidden);
  });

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
