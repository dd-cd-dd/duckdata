<script lang="ts">
  import { change } from "../../palette";
  import { CLAMP, formatChange } from "./format";

  // The diverging scale's key: what a cell measures, its ramp, and that the ends take the rest.
  const RAMP = Array.from({ length: 21 }, (_, i) => change(i - 10)).join(", ");
  let { label }: { label: string } = $props();
</script>

<p class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-secondary">
  {label}
  <span class="inline-flex items-center gap-1 tabular-nums">
    {formatChange(-CLAMP, 0)}
    <span
      class="h-3 w-40 border border-ink"
      style:background="linear-gradient(to right, {RAMP})"
      aria-hidden="true"
    ></span>
    {formatChange(CLAMP, 0)}
  </span>
  and beyond; hover a cell for its value.
</p>
