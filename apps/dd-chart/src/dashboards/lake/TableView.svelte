<script lang="ts">
  import type { Snippet } from "svelte";
  import { plural } from "./format";

  // A chart's data as a table, closed until asked for.
  let { count, noun, children }: { count: number; noun: string; children: Snippet } = $props();
</script>

<details class="text-sm">
  <summary class="cursor-pointer select-none">Table view ({plural(count, noun)})</summary>
  <div class="mt-2 overflow-x-auto">
    {@render children()}
  </div>
</details>
