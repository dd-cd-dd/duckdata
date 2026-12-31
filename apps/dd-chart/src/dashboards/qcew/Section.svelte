<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import Loaded from "./Loaded.svelte";

  // Every section: one figure, with a title, a deck saying what data it shows, its controls, the
  // chart its read draws, then the table.
  let {
    title,
    deck,
    load,
    what,
    height,
    controls,
    children,
    table,
  }: {
    title: string;
    /** Before the read has landed it is asked without the data. */
    deck: string | ((data?: T) => string);
    load: Promise<T>;
    what: string;
    height: string;
    controls?: Snippet;
    children: Snippet<[T]>;
    table?: Snippet<[T]>;
  } = $props();
</script>

<section class="figure space-y-3">
  <Loaded {load} {what} {height} {children} {table}>
    {#snippet head(data?: T)}
      <header>
        <h2 class="text-lg font-semibold">{title}</h2>
        <p class="text-sm text-secondary">{typeof deck === "string" ? deck : deck(data)}</p>
      </header>
      {@render controls?.()}
    {/snippet}
  </Loaded>
</section>
