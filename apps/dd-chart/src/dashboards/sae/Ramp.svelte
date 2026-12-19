<script lang="ts">
  import { plotly } from "../../palette";

  // The key to a diverging() colour scale: its two ends' labels either side of the ramp.
  let { low, high }: { low: string; high: string } = $props();
</script>

<div class="font-chart flex flex-wrap items-center gap-x-2 text-xs text-[#666]" aria-hidden="true">
  <span>{low}</span>
  <span
    class="inline-block h-2.5 w-40"
    style:background-image="linear-gradient(to right, {plotly.diverging.join(', ')})"
  ></span>
  <span>{high}</span>
</div>
