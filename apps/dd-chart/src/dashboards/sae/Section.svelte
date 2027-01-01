<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: one figure with its title; while `load` runs, a grey box as tall as what follows;
  // once it resolves, a deck saying what data it shows, the chart and its data as a table, closed
  // until asked for; or what could not be read.
  let {
    title,
    deck,
    load,
    reading,
    height,
    children,
    summary,
    head,
    rows,
  }: {
    title: string;
    deck: (data: T) => string;
    load: Promise<T>;
    /** What is being read: "state jobs" makes "Reading state jobs…". */
    reading: string;
    /** Tailwind height classes for the grey box, for the deck, the chart and the summary under it. */
    height: string;
    /** The controls, the key and the chart. */
    children: Snippet<[T]>;
    /** What the table lists: "387 metros". */
    summary: (data: T) => string;
    /** The table's header cells, and its body's rows. */
    head: Snippet<[T]>;
    rows: Snippet<[T]>;
  } = $props();
</script>

<section class="figure space-y-3">
  <h2 class="text-lg font-semibold">{title}</h2>
  {#await load}
    <div class="grid place-items-center rounded bg-wash {height}">
      <p class="text-sm text-secondary">Reading {reading}…</p>
    </div>
  {:then data}
    <p class="-mt-3 text-sm text-secondary">{deck(data)}</p>
    {@render children(data)}
    <details class="text-sm">
      <summary class="cursor-pointer select-none">Table view ({summary(data)})</summary>
      <div class="mt-2 max-h-96 overflow-auto">
        <table class="w-full border-collapse text-[13px]">
          <thead class="sticky top-0 border-b border-axis bg-surface"
            ><tr>{@render head(data)}</tr></thead
          >
          <tbody>{@render rows(data)}</tbody>
        </table>
      </div>
    </details>
  {:catch error}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      Could not read {reading}: {String(error)}
    </p>
  {/await}
</section>
