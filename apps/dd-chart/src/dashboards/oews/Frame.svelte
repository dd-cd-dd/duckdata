<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: on the chart's ground a title, a deck saying how to read the marks, then the
  // chart, a placeholder while it reads, or the error it failed with; below it, on the page, the
  // notes and the table.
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
    /** What the read fetches, for "Reading …" and "Could not read …". */
    reading: string;
    /** The placeholder's Tailwind height classes, about the height of the chart and its notes. */
    height: string;
    /** The takeaway, the controls and the chart, with its key. */
    children: Snippet<[T]>;
    /** What reads outside the chart: the reading notes and the table view. */
    notes?: Snippet<[T]>;
  } = $props();
</script>

<section class="space-y-3">
  <div class="chart-ground space-y-3">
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
  </div>
  {#await load then data}
    {@render notes?.(data)}
  {:catch}
    <!-- The card says why. -->
  {/await}
</section>
