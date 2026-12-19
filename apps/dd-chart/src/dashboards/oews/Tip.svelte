<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip box, placed in px within its chart's relative container: by its left or right
  // edge and its top or bottom edge.
  let {
    left,
    right,
    top,
    bottom,
    width = 256,
    children,
  }: {
    left?: number | undefined;
    right?: number | undefined;
    top?: number | undefined;
    bottom?: number | undefined;
    width?: number;
    children: Snippet;
  } = $props();

  const px = (n: number | undefined): string | undefined =>
    n === undefined ? undefined : `${String(n)}px`;
</script>

<div
  class="font-chart pointer-events-none absolute z-10 rounded border border-[#e7e7e7] bg-white px-2.5 py-2 text-xs text-[#191919] shadow-sm"
  style:width={px(width)}
  style:left={px(left)}
  style:right={px(right)}
  style:top={px(top)}
  style:bottom={px(bottom)}
>
  {@render children()}
</div>
