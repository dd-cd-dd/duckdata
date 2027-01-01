<script lang="ts" generics="T">
  import type { Snippet } from "svelte";

  /**
   * Text, or a function of the value drawn where it has figures: given none, before the first value
   * or on a failure, it says the same without them.
   */
  type Words = string | ((value?: T) => string);

  // Every section: one figure, with its number on the page, a title (one finding), a deck saying
  // what a mark is, its control, the chart, a note of the one caveat it is misread without, and the
  // table. When `load` is replaced (a new pick), the last value stays, faded, until the new one is in.
  let {
    position,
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
    /** Its place on the page, from 1, as the list of charts numbers it. */
    position: number;
    /** One sentence, one finding, no full stop. */
    title: Words;
    /** One sentence: what a mark is and the unit. */
    deck: Words;
    load: Promise<T>;
    /** What the section reads, for its placeholder and its error: "entities by country". */
    what: string;
    /** The chart's height with its key once drawn, held while it loads: "360px". */
    height: string;
    /** The one caveat without which the chart is misread, under it. */
    note: Words;
    /** The section's one RadioGroup, where a second view is a second reading. */
    controls?: Snippet;
    /** The chart and its key. */
    children: Snippet<[T]>;
    /** Below the chart: the one table view. */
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
  const drawn = $derived(failed?.load === load ? undefined : shown);
  const stale = $derived(drawn !== undefined && drawn.load !== load);
  const say = (words: Words): string => (typeof words === "string" ? words : words(drawn?.value));
</script>

<section id="gleif-{position}" class="figure space-y-3">
  <header>
    <p class="font-chart pb-0.5 text-xs font-semibold tracking-wider text-secondary uppercase">
      Chart {position}
    </p>
    <h3 class="text-lg font-semibold">{say(title)}</h3>
    <p class="text-sm text-secondary">{say(deck)}</p>
  </header>
  {@render controls?.()}
  {#if failed?.load === load}
    <p class="on-white rounded px-2 py-1 text-sm text-red-700">
      Could not read {what}: {failed.error}
    </p>
  {:else if drawn === undefined}
    <div style:height class="grid place-items-center rounded bg-wash text-sm text-secondary">
      Reading {what}…
    </div>
  {:else}
    <div class={["space-y-3 transition-opacity", stale && "opacity-50"]} aria-busy={stale}>
      {@render children(drawn.value)}
    </div>
  {/if}
  <p class="max-w-4xl text-xs text-secondary">{say(note)}</p>
  {#if drawn !== undefined}
    <div class={["space-y-3 transition-opacity", stale && "opacity-50"]} aria-busy={stale}>
      {@render table(drawn.value)}
    </div>
  {/if}
</section>
