<script lang="ts">
  import type { Snippet } from "svelte";
  import { formatCount } from "./format";

  // A chart's data as a table, closed and not rendered until asked for. The children are the
  // table's head and body rows: cells are right-aligned figures except the first, which names the
  // row; a text cell elsewhere says so with text-left!.
  let { count, noun, children }: { count: number; noun: string; children: Snippet } = $props();
  let open = $state(false);
</script>

<details class="text-sm" bind:open>
  <summary class="cursor-pointer select-none">Table view ({formatCount(count)} {noun})</summary>
  {#if open}
    <div class="mt-2 max-h-96 overflow-auto">
      <table
        class="w-full border-collapse text-[13px] [&_td]:px-2 [&_td]:py-1 [&_td]:text-right [&_td]:tabular-nums [&_td:first-child]:text-left [&_th]:px-2 [&_th]:py-1.5 [&_th]:text-right [&_th]:font-medium [&_th]:whitespace-nowrap [&_th:first-child]:text-left [&_thead]:sticky [&_thead]:top-0 [&_thead]:bg-white [&_thead_tr]:border-[#c2c2c2] [&_tr]:border-b [&_tr]:border-[#e7e7e7] [&_tbody_tr:hover]:bg-[#f5f5f5]"
      >
        {@render children()}
      </table>
    </div>
  {/if}
</details>
