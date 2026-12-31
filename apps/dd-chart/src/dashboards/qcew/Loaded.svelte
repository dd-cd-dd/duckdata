<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Inside a figure, a heading and, below it, what a read draws once it lands, then its table: a
  // placeholder of the drawn height while it is pending, the error if it fails. While a new `load`
  // is pending the last data stays, faded.
  let {
    load,
    what,
    height,
    head,
    children,
    table,
  }: {
    load: Promise<T>;
    /** What is read, for the placeholder and the error: "county job counts". */
    what: string;
    /** The drawn height, held while it loads so nothing below jumps. */
    height: string;
    /** The title and the controls, up before the read has landed; the data is for a title that names its year. */
    head: Snippet<[data?: T]>;
    /** The chart, with its key. */
    children: Snippet<[T]>;
    /** Below the chart: the table view. */
    table?: Snippet<[T]> | undefined;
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

{@render head(shown?.data)}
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
