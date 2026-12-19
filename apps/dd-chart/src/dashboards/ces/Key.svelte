<script lang="ts">
  import { change } from "../../palette";
  import { CLAMP, formatChange } from "./format";

  // The diverging scale's key: what a cell measures, its steps, and that the ends take the rest.
  const STEPS = [-10, -8, -6, -4, -2, 0, 2, 4, 6, 8, 10];
  let { label }: { label: string } = $props();
</script>

<p class="font-chart flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-secondary">
  {label}
  <span class="inline-flex items-center gap-1 tabular-nums">
    {formatChange(-CLAMP, 0)}
    <span class="inline-flex" aria-hidden="true">
      {#each STEPS as step (step)}
        <span class="h-2.5 w-3.5" style:background-color={change(step)}></span>
      {/each}
    </span>
    {formatChange(CLAMP, 0)}
  </span>
  and beyond; hover a cell for its value.
</p>
