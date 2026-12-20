<script lang="ts">
  import { change } from "../../palette";
  import type { Ends } from "./ui";

  // The key to a diverging() colour scale: its two ends' labels either side of the ramp, and the
  // value it diverges from on the ramp's palest point.
  let {
    low,
    centre = "0",
    high,
    ends = [-1, 1],
  }: {
    low: string;
    centre?: string;
    high: string;
    /** As the scale's own. */
    ends?: Ends;
  } = $props();
  const stops = $derived(
    Array.from({ length: 31 }, (_, i) => change(ends[0] + (i / 30) * (ends[1] - ends[0]))),
  );
  const middle = $derived((-100 * ends[0]) / (ends[1] - ends[0]));
</script>

<div
  class="font-chart flex flex-wrap items-center gap-x-2 text-xs text-secondary"
  aria-hidden="true"
>
  <span>{low}</span>
  <span
    class="relative inline-block h-3.5 w-40 border border-ink"
    style:background-image="linear-gradient(to right, {stops.join(', ')})"
    ><span class="absolute -translate-x-1/2 text-[10px] leading-3 text-ink" style:left="{middle}%"
      >{centre}</span
    ></span
  >
  <span>{high}</span>
</div>
