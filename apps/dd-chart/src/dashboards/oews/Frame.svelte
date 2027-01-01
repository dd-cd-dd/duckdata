<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import { loadYear } from "./data";

  // Every section: one figure, with a title, a deck saying what data it shows, then the
  // chart, a placeholder while it reads, or the error it failed with, and the table.
  let {
    title,
    deck,
    load,
    reading,
    height,
    children,
    summary,
    table,
  }: {
    title: string;
    /** Text, or a function of the latest May's name where it says which May it shows: "May 2025". */
    deck: string | ((may: string) => string);
    load: Promise<T>;
    /** What the read fetches, for "Reading …" and "Could not read …". */
    reading: string;
    /** The placeholder's Tailwind height classes, about the height of the chart and its key. */
    height: string;
    /** The controls and the chart, with its key. */
    children: Snippet<[T]>;
    /** What the table view holds: "530 areas". */
    summary?: (data: T) => string;
    /**
     * Its thead and tbody. Cells are right-aligned figures except the first, which names the row; a
     * text cell elsewhere says so with text-left!.
     */
    table?: Snippet<[T]>;
  } = $props();

  let may = $state("the latest May");
  // Where the year cannot be read, neither can the chart, which says why.
  loadYear().then(
    (year) => (may = `May ${String(year)}`),
    () => undefined,
  );
  // The table is not rendered until asked for.
  let open = $state(false);
</script>

<section class="figure space-y-3">
  <header>
    <h2 class="text-lg font-semibold">{title}</h2>
    <p class="text-sm text-secondary">{typeof deck === "string" ? deck : deck(may)}</p>
  </header>
  {#await load}
    <div class={["grid place-items-center rounded bg-wash", height]}>
      <p class="text-sm text-secondary">Reading {reading}…</p>
    </div>
  {:then data}
    {@render children(data)}
    {#if table && summary}
      <details class="text-sm" bind:open>
        <summary class="cursor-pointer select-none">Table view ({summary(data)})</summary>
        {#if open}
          <div class="mt-2 max-h-96 overflow-auto">
            <table
              class="w-full border-collapse text-[13px] [&_td]:px-2 [&_td]:py-1 [&_td]:text-right [&_td]:tabular-nums [&_td:first-child]:text-left [&_th]:px-2 [&_th]:py-1.5 [&_th]:text-right [&_th]:font-medium [&_th]:whitespace-nowrap [&_th:first-child]:text-left [&_thead]:sticky [&_thead]:top-0 [&_thead]:bg-surface [&_thead_tr]:border-axis [&_tr]:border-b [&_tr]:border-hairline [&_tbody_tr:hover]:bg-wash"
            >
              {@render table(data)}
            </table>
          </div>
        {/if}
      </details>
    {/if}
  {:catch error}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      Could not read {reading}: {String(error)}
    </p>
  {/await}
</section>
