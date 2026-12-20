<script lang="ts">
  import type { Snippet } from "svelte";

  // Every section's frame: its title, a line on how to read it, then its content. A section of
  // charts lies on the chosen background whole; one of controls stays on the white page.
  let {
    title,
    deck,
    ground = false,
    children,
  }: { title: string; deck: string; ground?: boolean; children: Snippet } = $props();
</script>

<section>
  <!-- LayerChart's halo behind its axis labels is in --color-surface-100, and white without it. -->
  <div class={["space-y-5", ground && "chart-ground [--color-surface-100:var(--page)]"]}>
    <header>
      <h2 class="text-lg font-semibold">{title}</h2>
      <p class="max-w-4xl text-sm text-secondary">{deck}</p>
    </header>
    {@render children()}
  </div>
</section>
