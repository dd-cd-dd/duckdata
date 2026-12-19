<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section's frame: its title, a deck saying how to read the marks, then what its read
  // returns, a placeholder of the chart's height while it reads, or the error it failed with.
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
    /** What the read fetches, for "Reading …" and "Could not read …". */
    reading: string;
    /** The placeholder's Tailwind height classes, about the height of what replaces it. */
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
    <div class={["grid place-items-center rounded bg-wash", height]}>
      <p class="text-sm text-secondary">Reading {reading}…</p>
    </div>
  {:then data}
    {@render children(data)}
  {:catch error}
    <p class="text-sm text-red-700">Could not read {reading}: {String(error)}</p>
  {/await}
</section>
