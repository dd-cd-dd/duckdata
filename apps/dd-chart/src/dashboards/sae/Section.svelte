<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: its title and a deck saying how to read it, then a grey box the chart's height
  // while `load` runs, the chart once it resolves, or what could not be read.
  let {
    title,
    deck,
    load,
    reading,
    height,
    children,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    /** What is being read: "state jobs" makes "Reading state jobs…". */
    reading: string;
    /** Tailwind height classes for the placeholder. */
    height: string;
    children: Snippet<[T]>;
  } = $props();
</script>

<section class="space-y-3">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{deck}</p>
  </header>
  {#await load}
    <div class="grid place-items-center rounded bg-wash {height}">
      <p class="text-sm text-secondary">Reading {reading}…</p>
    </div>
  {:then data}
    {@render children(data)}
  {:catch error}
    <p class="text-sm text-red-700">Could not read {reading}: {String(error)}</p>
  {/await}
</section>
