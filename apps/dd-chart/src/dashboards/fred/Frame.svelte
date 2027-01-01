<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: one figure, with a title, a deck saying what data it shows, its controls, the
  // chart and the table. When `load` is replaced (a new pick), the last value stays, faded, until
  // the new one is in.
  let {
    title,
    deck,
    load,
    what,
    height,
    controls,
    children,
    summary,
    table,
  }: {
    title: string;
    deck: string;
    load: Promise<T>;
    /** What the section reads, for its placeholder and its error. */
    what: string;
    /** The chart's height once drawn, held while it loads. */
    height: string;
    controls?: Snippet;
    /** The chart and its key. */
    children: Snippet<[T]>;
    /** What the table view holds: "50 groups". */
    summary: (value: T) => string;
    /** Its thead and tbody. Cells align right, but for each row's first and those with class="text-left". */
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
  // The table is not rendered until asked for.
  let open = $state(false);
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
      <details class="text-sm" bind:open>
        <summary class="cursor-pointer select-none">Table view ({summary(shown.value)})</summary>
        {#if open}
          <div class="mt-2 max-h-96 overflow-auto">
            <table class="w-full border-collapse text-[13px] tabular-nums">
              {@render table(shown.value)}
            </table>
          </div>
        {/if}
      </details>
    </div>
  {/if}
</section>

<style>
  @layer components {
    table :global(th) {
      padding: 0.375rem 0.5rem;
      font-weight: 500;
      white-space: nowrap;
    }
    table :global(td) {
      padding: 0.25rem 0.5rem;
    }
    table :global(:is(th, td)) {
      text-align: right;
    }
    table :global(:is(thead > tr:first-child, tbody > tr) > :first-child) {
      text-align: left;
    }
    table :global(thead) {
      position: sticky;
      top: 0;
      background: var(--surface);
    }
    table :global(thead > tr:last-child) {
      border-bottom: 1px solid var(--ink-axis);
    }
    table :global(tbody > tr) {
      border-bottom: 1px solid var(--ink-hairline);
    }
  }
</style>
