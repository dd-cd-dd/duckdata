<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import Loaded from "./Loaded.svelte";

  // Every section: a card with a title, a deck saying how to read it, its controls and the chart its
  // read draws, then the notes and the table on the page.
  let {
    title,
    deck,
    load,
    what,
    height,
    controls,
    children,
    notes,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    what: string;
    height: string;
    controls?: Snippet;
    children: Snippet<[T]>;
    notes?: Snippet<[T]>;
  } = $props();
</script>

<section class="space-y-3">
  <Loaded {load} {what} {height} {children} {notes}>
    {#snippet head()}
      <header>
        <h2 class="text-lg font-semibold">{title}</h2>
        <p class="text-sm text-secondary">{deck}</p>
      </header>
      {@render controls?.()}
    {/snippet}
  </Loaded>
</section>
