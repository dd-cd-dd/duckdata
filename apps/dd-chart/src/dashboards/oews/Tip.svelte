<script lang="ts">
  import type { Snippet } from "svelte";

  // The one tooltip box, placed in px within its chart's relative container by its left edge and its
  // top or bottom edge. It never leaves the container sideways, wherever `left` asks for.
  let {
    left,
    top,
    bottom,
    width = 256,
    children,
  }: {
    left: number;
    top?: number | undefined;
    bottom?: number | undefined;
    width?: number;
    children: Snippet;
  } = $props();
</script>

<div
  class="on-white font-chart pointer-events-none absolute z-10 max-w-full rounded border border-hairline px-2.5 py-2 text-xs shadow-sm"
  style:width="{width}px"
  style:left="clamp(0px, {left}px, 100% - {width}px)"
  style:top={top === undefined ? undefined : `${String(top)}px`}
  style:bottom={bottom === undefined ? undefined : `${String(bottom)}px`}
>
  {@render children()}
</div>
