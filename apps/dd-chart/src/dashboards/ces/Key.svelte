<script lang="ts">
  import { diverging, formatChange, type HeatScale } from "./format";

  // The diverging scale's key: its ramp, whose ends take the rest.
  let { scale }: { scale: HeatScale } = $props();
  const ramp = $derived(
    Array.from({ length: 21 }, (_, i) => diverging((i / 10 - 1) * scale.clamp, scale)).join(", "),
  );
</script>

<p class="tick font-chart flex items-center gap-1.5">
  {formatChange(-scale.clamp, 0)} or less
  <span class="h-3 w-32" style:background="linear-gradient(to right, {ramp})" aria-hidden="true"
  ></span>
  {formatChange(scale.clamp, 0)} or more
</p>
