<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: on the chart's ground its title, a deck saying how to read it, then a grey box
  // the chart's height while `load` runs, the chart once it resolves, or what could not be read;
  // below it, on the page, the notes and the table.
  let {
    title,
    deck,
    load,
    reading,
    height,
    children,
    notes,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    /** What is being read: "state jobs" makes "Reading state jobs…". */
    reading: string;
    /** Tailwind height classes for the placeholder. */
    height: string;
    /** The takeaway, the controls, the key and the chart. */
    children: Snippet<[T]>;
    /** What reads outside the chart: the reading notes and the table view. */
    notes: Snippet<[T]>;
  } = $props();
</script>

<section class="space-y-3">
  <div class="chart-ground space-y-3">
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
      <p class="on-white rounded px-2 py-1 text-sm text-red-700">
        Could not read {reading}: {String(error)}
      </p>
    {/await}
  </div>
  {#await load then data}
    {@render notes(data)}
  {:catch}
    <!-- The card says what failed. -->
  {/await}
</section>
