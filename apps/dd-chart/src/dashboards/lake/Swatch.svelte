<script lang="ts">
  import { HATCH, INK, type Paint } from "./palette";

  // A node's colour as a small outlined square, hatched for the raw layer.
  let { paint, size = 10 }: { paint: Paint; size?: number } = $props();
</script>

<span
  class="inline-block shrink-0 rounded-[2px] align-[-1px]"
  style:width="{size}px"
  style:height="{size}px"
  style:background-color={paint.fill}
  style:box-shadow="inset 0 0 0 0.75px {INK.primary}"
  style:background-image={paint.raw ? HATCH.css : "none"}
  aria-hidden="true"
></span>
