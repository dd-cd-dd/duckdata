<script lang="ts">
  import type { Snippet } from "svelte";

  // A chart's data as a table, closed (and not rendered) until asked for. Cells are numbers,
  // right-aligned, except each row's first; a cell of text says so with class="text-left".
  let { summary, children }: { summary: string; children: Snippet } = $props();
  let open = $state(false);
</script>

<details class="text-sm" bind:open>
  <summary class="cursor-pointer select-none">Table view ({summary})</summary>
  {#if open}
    <div class="mt-2 max-h-96 overflow-auto">
      <table class="w-full border-collapse text-[13px] tabular-nums">{@render children()}</table>
    </div>
  {/if}
</details>

<style>
  @layer components {
    table :global(th) {
      padding: 0.375rem 0.5rem;
      font-weight: 500;
      white-space: nowrap;
    }
    table :global(td) {
      padding: 0.25rem 0.5rem;
    }
    table :global(:is(th, td)) {
      text-align: right;
    }
    table :global(:is(thead > tr:first-child, tbody > tr) > :first-child) {
      text-align: left;
    }
    table :global(thead) {
      position: sticky;
      top: 0;
      background: var(--surface);
    }
    table :global(thead > tr:last-child) {
      border-bottom: 1px solid var(--ink-axis);
    }
    table :global(tbody > tr) {
      border-bottom: 1px solid var(--ink-hairline);
    }
  }
</style>
