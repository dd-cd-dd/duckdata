<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: the static title and a deck saying how to read the marks.
  let { title, deck, children }: { title: string; deck: string; children: Snippet } = $props();
</script>

<section class="space-y-3">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{deck}</p>
  </header>
  {@render children()}
</section>
