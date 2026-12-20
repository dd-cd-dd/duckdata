<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: on the chart's ground a title, a deck saying how to read the marks, its controls,
  // then the takeaway and the chart; below it, on the page, the notes and the table. When `load` is
  // replaced (a new pick), the last value stays, faded, until the new one is in.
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
    /** What the section reads, for its placeholder and its error. */
    what: string;
    /** The chart's height once drawn, held while it loads. */
    height: string;
    controls?: Snippet;
    /** The takeaway, the chart and its key. */
    children: Snippet<[T]>;
    /** What reads outside the chart: the reading notes and the table view. */
    notes: Snippet<[T]>;
  } = $props();

  let shown = $state.raw<{ readonly load: Promise<T>; readonly value: T }>();
  let failed = $state.raw<{ readonly load: Promise<T>; readonly error: string }>();
  $effect(() => {
    const asked = load;
    asked.then(
      (value) => {
        if (load === asked) shown = { load: asked, value };
      },
      (error: unknown) => {
        if (load === asked) failed = { load: asked, error: String(error) };
      },
    );
  });
  const stale = $derived(shown !== undefined && shown.load !== load);
</script>

<section class="space-y-3">
  <div class="chart-ground space-y-3">
    <header>
      <h2 class="text-lg font-semibold">{title}</h2>
      <p class="text-sm text-secondary">{deck}</p>
    </header>
    {@render controls?.()}
    {#if failed?.load === load}
      <p class="on-white rounded px-2 py-1 text-sm text-red-700">
        Could not read {what}: {failed.error}
      </p>
    {:else if shown === undefined}
      <div style:height class="grid place-items-center rounded bg-wash text-sm text-secondary">
        Reading {what}…
      </div>
    {:else}
      <div class={["space-y-3 transition-opacity", stale && "opacity-50"]} aria-busy={stale}>
        {@render children(shown.value)}
      </div>
    {/if}
  </div>
  {#if shown !== undefined && failed?.load !== load}
    <div class={["space-y-3 transition-opacity", stale && "opacity-50"]} aria-busy={stale}>
      {@render notes(shown.value)}
    </div>
  {/if}
</section>
