<script lang="ts">
  import { HATCH, type Paint } from "./palette";

  // A node's colour as a small square, hatched for the raw layer.
  let { paint, size = 10 }: { paint: Paint; size?: number } = $props();
</script>

<span
  class="inline-block shrink-0 rounded-[2px] align-[-1px]"
  style:width="{size}px"
  style:height="{size}px"
  style:background-color={paint.fill}
  style:background-image={paint.raw ? HATCH.css : "none"}
  aria-hidden="true"
></span>
