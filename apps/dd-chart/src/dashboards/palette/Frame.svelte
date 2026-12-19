<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: its title, a line on how to read it, then its content.
  let { title, deck, children }: { title: string; deck: string; children: Snippet } = $props();
</script>

<section class="space-y-5">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="max-w-4xl text-sm">{deck}</p>
  </header>
  {@render children()}
</section>
