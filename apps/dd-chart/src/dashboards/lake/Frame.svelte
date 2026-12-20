<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: one figure, with the title, a deck saying what the marks are, the
  // chart, then its table.
  let {
    title,
    deck,
    children,
    table,
  }: { title: string; deck: string; children: Snippet; table?: Snippet } = $props();
</script>

<section class="figure space-y-3">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{deck}</p>
  </header>
  {@render children()}
  {@render table?.()}
</section>
