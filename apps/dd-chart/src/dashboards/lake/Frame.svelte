<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: one figure, with the title, a deck saying how to read the marks, the
  // chart, then whatever is read below it.
  let {
    title,
    deck,
    children,
    notes,
  }: { title: string; deck: string; children: Snippet; notes?: Snippet } = $props();
</script>

<section class="figure space-y-3">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{deck}</p>
  </header>
  {@render children()}
  {@render notes?.()}
</section>
