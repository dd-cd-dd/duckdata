<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: one figure, with a title, a deck saying what data it shows, its controls, the
  // chart, a note of what the register cannot say, and the table. When `load` is replaced (a new
  // pick), the last value stays, faded, until the new one is in.
  let {
    title,
    deck,
    load,
    what,
    height,
    note,
    controls,
    children,
    table,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    /** What the section reads, for its placeholder and its error: "returns by quarter". */
    what: string;
    /** The chart's height once drawn, held while it loads: "360px". */
    height: string;
    /** One caveat a reader needs to read the chart right, under it. */
    note?: string;
    controls?: Snippet;
    /** The chart and its key. */
    children: Snippet<[T]>;
    /** Below the chart: the table view. */
    table: Snippet<[T]>;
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

<section class="figure space-y-3">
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
  {#if note !== undefined}
    <p class="max-w-4xl text-xs text-secondary">{note}</p>
  {/if}
  {#if shown !== undefined && failed?.load !== load}
    <div class={["space-y-3 transition-opacity", stale && "opacity-50"]} aria-busy={stale}>
      {@render table(shown.value)}
    </div>
  {/if}
</section>
