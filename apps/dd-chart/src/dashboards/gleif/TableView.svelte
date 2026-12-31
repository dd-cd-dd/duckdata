<script lang="ts">
  import type { Snippet } from "svelte";

  // A section's one table: the chart's data, closed (and not rendered) until asked for, under a
  // short caption that holds what the title, deck and note have no room for: the method, what was
  // counted and what was not, the facts typed in. Checks and asides the table can be read without
  // go under it, as `detail`, so the rows are never a screen of prose away. Cells are numbers,
  // right-aligned, except each row's first; a cell of text says so with class="text-left".
  let {
    summary,
    caption,
    detail,
    children,
  }: {
    /** What the rows are, in the line that opens it: "46 countries". */
    summary: string;
    /** Sentences above the table, some 600 characters at most; each string of a list is a paragraph. */
    caption?: string | readonly string[];
    /** Paragraphs under the table: the checks behind the chart's words, and what else was found. */
    detail?: readonly string[];
    /** The `<thead>` and `<tbody>`. */
    children: Snippet;
  } = $props();
  let open = $state(false);
  const id = $props.id();
  const paragraphs = $derived(
    caption === undefined ? [] : typeof caption === "string" ? [caption] : caption,
  );
</script>

<details class="text-sm" bind:open>
  <summary class="cursor-pointer select-none">Table view ({summary})</summary>
  {#if open}
    {#if paragraphs.length > 0}
      <div {id} class="mt-2 max-w-4xl space-y-1.5 text-[13px] text-secondary">
        {#each paragraphs as paragraph (paragraph)}
          <p>{paragraph}</p>
        {/each}
      </div>
    {/if}
    <div class="mt-2 max-h-96 overflow-auto">
      <table
        class="w-full border-collapse text-[13px] tabular-nums"
        aria-describedby={paragraphs.length > 0 ? id : undefined}
      >
        {@render children()}
      </table>
    </div>
    {#if detail !== undefined && detail.length > 0}
      <div class="mt-3 max-w-4xl space-y-1.5 text-[13px] text-secondary">
        {#each detail as paragraph (paragraph)}
          <p>{paragraph}</p>
        {/each}
      </div>
    {/if}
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
