<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: a card on the palette's ground with the title, a deck saying how to read
  // the marks and the chart, then whatever is read outside the chart, on the page.
  let {
    title,
    deck,
    children,
    notes,
  }: { title: string; deck: string; children: Snippet; notes?: Snippet } = $props();
</script>

<section class="space-y-3">
  <!-- LayerChart's halo behind its axis labels is in --color-surface-100, and white without it. -->
  <div class="chart-ground space-y-3 [--color-surface-100:var(--page)]">
    <header>
      <h2 class="text-lg font-semibold">{title}</h2>
      <p class="text-sm text-secondary">{deck}</p>
    </header>
    {@render children()}
  </div>
  {@render notes?.()}
</section>
