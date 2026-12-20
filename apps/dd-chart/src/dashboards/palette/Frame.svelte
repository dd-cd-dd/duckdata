<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: its title, a line on how to read it, then its content. A section of
  // charts is one figure, with its border; one of controls has none.
  let {
    title,
    deck,
    figure = false,
    children,
  }: { title: string; deck: string; figure?: boolean; children: Snippet } = $props();
</script>

<section class={["space-y-5", figure && "figure"]}>
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="max-w-4xl text-sm text-secondary">{deck}</p>
  </header>
  {@render children()}
</section>
