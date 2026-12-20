<script lang="ts">
  import { diverging, formatChange, type HeatScale } from "./format";

  // The diverging scale's key: what a cell measures, its ramp, and that the ends take the rest.
  let { label, scale }: { label: string; scale: HeatScale } = $props();
  const ramp = $derived(
    Array.from({ length: 21 }, (_, i) => diverging((i / 10 - 1) * scale.clamp, scale)).join(", "),
  );
</script>

<p class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-secondary">
  {label}
  <span class="inline-flex items-center gap-1 tabular-nums">
    {formatChange(-scale.clamp, 0)}
    <span
      class="h-3 w-40 border border-ink"
      style:background="linear-gradient(to right, {ramp})"
      aria-hidden="true"
    ></span>
    {formatChange(scale.clamp, 0)}
  </span>
  and beyond; hover a cell for its value.
</p>
