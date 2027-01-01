<script lang="ts">
  import type { Snippet } from "svelte";

  // A section's one table: the chart's data, not rendered until asked for, under a short caption.
  // Cells are numbers, right-aligned, except each row's first; others of text take "text-left".
  let {
    summary,
    caption = [],
    children,
  }: {
    /** What the rows are, in the line that opens it: "46 quarters". */
    summary: string;
    /** Paragraphs above the table: how the rows are counted, and any fact typed in. */
    caption?: readonly string[];
    /** The `<thead>` and `<tbody>`. */
    children: Snippet;
  } = $props();
  let open = $state(false);
  const id = $props.id();
</script>

<details class="text-sm" bind:open>
  <summary class="cursor-pointer select-none">Table view ({summary})</summary>
  {#if open}
    <div {id} class="mt-2 max-w-4xl space-y-1.5 text-[13px] text-secondary">
      {#each caption as paragraph (paragraph)}
        <p>{paragraph}</p>
      {/each}
    </div>
    <div class="mt-2 max-h-96 overflow-auto">
      <table class="w-full border-collapse text-[13px] tabular-nums" aria-describedby={id}>
        {@render children()}
      </table>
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
