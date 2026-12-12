<script lang="ts">
  import type { Snippet } from "svelte";

  // A chart's data as a table, closed until asked for.
  let { summary, children }: { summary: string; children: Snippet } = $props();
</script>

<details class="text-sm">
  <summary class="cursor-pointer select-none">Table view ({summary})</summary>
  <div class="mt-2 max-h-96 overflow-auto">
    <table class="w-full border-collapse text-[13px]">
      {@render children()}
    </table>
  </div>
</details>
