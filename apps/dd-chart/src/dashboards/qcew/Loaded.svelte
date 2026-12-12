<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // What a read draws once it lands: a placeholder of the drawn height while it is pending, the
  // error if it fails. While a new `load` is pending the last data stays on screen, faded.
  let {
    load,
    what,
    height,
    children,
  }: {
    load: Promise<T>;
    /** What is read, for the placeholder and the error: "county job counts". */
    what: string;
    /** The drawn height, held while it loads so nothing below jumps. */
    height: string;
    children: Snippet<[T]>;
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

{#if failed?.load === load}
  <p class="text-sm text-red-700">Could not read {what}: {failed.error}</p>
{:else if shown === undefined}
  <div style:height class="grid place-items-center rounded bg-[#f7f7f7]">
    <p class="text-sm text-[#666]">Reading {what}…</p>
  </div>
{:else}
  <div class={["space-y-3 transition-opacity", stale && "opacity-40"]} aria-busy={stale}>
    {@render children(shown.data)}
  </div>
{/if}
