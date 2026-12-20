<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: on the chart's ground a title, a deck saying how to read it, the takeaway its
  // data gives, its controls, then the chart; below it, on the page, the notes and the table. While
  // a new `load` is pending the last one stays on screen, faded.
  let {
    title,
    deck,
    load,
    what,
    height,
    takeaway,
    controls,
    children,
    notes,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    /** What the section reads, for its placeholder and its error: "monthly payroll jobs". */
    what: string;
    /** The chart's height once drawn, held while it loads so nothing below jumps. */
    height: string;
    takeaway?: (data: T) => string;
    controls?: Snippet;
    /** The chart, with its key. */
    children: Snippet<[T]>;
    /** What reads outside the chart: the reading notes and the table view. */
    notes: Snippet<[T]>;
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

<section class="space-y-3">
  <!-- LayerChart rings its axis labels in surface-100, which is white unless it is told the ground. -->
  <div class="chart-ground space-y-3" style:--color-surface-100="var(--page)">
    <header>
      <h2 class="text-lg font-semibold">{title}</h2>
      <p class="text-sm text-secondary">{deck}</p>
    </header>
    {#if takeaway}
      <p class={["min-h-10 text-sm transition-opacity", stale && "opacity-40"]}>
        {shown === undefined ? "" : takeaway(shown.data)}
      </p>
    {/if}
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
      </div>
    {/if}
  </div>
  {#if shown !== undefined && failed?.load !== load}
    <div class={["space-y-3 transition-opacity", stale && "opacity-40"]} aria-busy={stale}>
      {@render notes(shown.data)}
    </div>
  {/if}
</section>
