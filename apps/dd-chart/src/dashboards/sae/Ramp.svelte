<script lang="ts">
  import { change } from "../../palette";

  // The key to a diverging() colour scale: its two ends' labels either side of the ramp.
  const STOPS = Array.from({ length: 21 }, (_, i) => change(i - 10));
  let { low, high }: { low: string; high: string } = $props();
</script>

<div
  class="font-chart flex flex-wrap items-center gap-x-2 text-xs text-secondary"
  aria-hidden="true"
>
  <span>{low}</span>
  <span
    class="inline-block h-3 w-40 border border-ink"
    style:background-image="linear-gradient(to right, {STOPS.join(', ')})"
  ></span>
  <span>{high}</span>
</div>
