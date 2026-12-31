<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: one figure, with a title, a deck saying what data it shows, its controls, what
  // its read draws once it lands, then the table. While a new `load` is pending the last data stays,
  // faded.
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
    /** What is read, for the placeholder and the error: "county job counts". */
    what: string;
    /** The drawn height, held while it loads so nothing below jumps. */
    height: string;
    controls?: Snippet;
    /** The chart, with its key. */
    children: Snippet<[T]>;
    table?: Snippet<[T]>;
  } = $props();

  let shown = $state.raw<{ readonly load: Promise<T>; readonly data: T }>();
  let failed = $state.raw<{ readonly load: Promise<T>; readonly error: string }>();
  $effect(() => {
    const asked = load;
    asked.then(
      (data) => {
        if (load === asked) shown = { load: asked, data };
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
    <p class="text-sm text-secondary">{typeof deck === "string" ? deck : deck(shown?.data)}</p>
  </header>
  {@render controls?.()}
  {#if failed?.load === load}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      Could not read {what}: {failed.error}
    </p>
  {:else if shown === undefined}
    <div style:height class="grid place-items-center rounded bg-wash">
      <p class="text-sm text-secondary">Reading {what}…</p>
    </div>
  {:else}
    <div class={["space-y-3 transition-opacity", stale && "opacity-40"]} aria-busy={stale}>
      {@render children(shown.data)}
      {@render table?.(shown.data)}
    </div>
  {/if}
</section>
