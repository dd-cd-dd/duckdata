<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: one figure, with a title, a deck saying what data it shows, then the
  // chart, a placeholder while it reads, or the error it failed with, and the table.
  let {
    title,
    deck,
    load,
    reading,
    height,
    children,
    table,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    /** What the read fetches, for "Reading …" and "Could not read …". */
    reading: string;
    /** The placeholder's Tailwind height classes, about the height of the chart and its key. */
    height: string;
    /** The controls and the chart, with its key. */
    children: Snippet<[T]>;
    /** Below the chart: the table view. */
    table?: Snippet<[T]>;
  } = $props();
</script>

<section class="figure space-y-3">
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
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      Could not read {reading}: {String(error)}
    </p>
  {/await}
  {#await load then data}
    {@render table?.(data)}
  {:catch}
    <!-- The message above says why. -->
  {/await}
</section>
