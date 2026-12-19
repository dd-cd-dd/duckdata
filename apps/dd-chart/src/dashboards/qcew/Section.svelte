<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import Loaded from "./Loaded.svelte";

  // Every section: a title, a deck saying how to read it, its controls, then what its read draws.
  let {
    title,
    deck,
    load,
    what,
    height,
    controls,
    children,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    what: string;
    height: string;
    controls?: Snippet;
    children: Snippet<[T]>;
  } = $props();
</script>

<section class="space-y-3">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{deck}</p>
  </header>
  {@render controls?.()}
  <Loaded {load} {what} {height} {children} />
</section>
