<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  // Every section: one figure, with its place on the page, a title (one finding), a deck saying
  // what a mark is, its control, the chart, a note of the one caveat it is misread without, and the
  // table. Words with a figure in them are functions of what was read.
  let {
    position,
    title,
    finding,
    deck,
    load,
    what,
    height,
    note,
    controls,
    children,
    table,
  }: {
    /** Its place among the ten, 1 to 10. */
    position: number;
    /** What the chart shows, with no figure in it: the title until the data is read. */
    title: string;
    /** The title after that: one sentence, no full stop. */
    finding: (value: T) => string;
    /** One sentence: what a mark is and the unit. */
    deck: string | ((value: T) => string);
    load: Promise<T>;
    /** What the section reads, for its placeholder and its error: "returns by quarter". */
    what: string;
    /** The chart's height with its key once drawn, held while it loads: "360px". */
    height: string;
    note: string | ((value: T) => string);
    /** The section's one RadioGroup, where a second view is a second reading. */
    controls?: Snippet;
    children: Snippet<[T]>;
    table: Snippet<[T]>;
  } = $props();
</script>

{#snippet head(title: string, deck: string)}
  <header>
    <p class="font-chart pb-0.5 text-xs font-semibold tracking-wider text-secondary uppercase">
      Chart {position}
    </p>
    <h3 class="text-lg font-semibold">{title}</h3>
    <p class="text-sm text-secondary">{deck}</p>
  </header>
{/snippet}

<section class="figure space-y-3" data-position={position}>
  {#await load}
    {@render head(title, typeof deck === "string" ? deck : "")}
    <div style:height class="grid place-items-center rounded bg-wash text-sm text-secondary">
      Reading {what}…
    </div>
  {:then value}
    {@render head(finding(value), typeof deck === "string" ? deck : deck(value))}
    {@render controls?.()}
    {@render children(value)}
    <p class="max-w-4xl text-xs text-secondary">{typeof note === "string" ? note : note(value)}</p>
    {@render table(value)}
  {:catch error}
    {@render head(title, typeof deck === "string" ? deck : "")}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">Could not read {what}: {error}</p>
  {/await}
</section>
