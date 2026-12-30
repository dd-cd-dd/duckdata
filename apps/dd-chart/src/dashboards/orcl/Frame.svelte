<script module lang="ts">
  /** The most characters a title, a deck and a note may have. */
  export const LIMITS = { title: 95, deck: 200, note: 250 } as const;

  /** How many sentences `text` has: full stops, question and exclamation marks that end a word. */
  const sentences = (text: string): number =>
    text.match(/[.?!][’”"')\]]*(?=\s|$)/g)?.length ?? (text.trim() === "" ? 0 : 1);

  /** What the page's rules for a section's words say against these, one line each; none is good. */
  export function faults(title: string, deck: string, note: string | undefined): string[] {
    const over = (name: keyof typeof LIMITS, text: string): string[] =>
      text.length > LIMITS[name]
        ? [`${name} has ${String(text.length)} characters, over ${String(LIMITS[name])}`]
        : [];
    return [
      ...over("title", title),
      ...(/[.]$/.test(title.trim()) ? ["title ends in a full stop"] : []),
      ...(/[()[\]]/.test(title) ? ["title has brackets"] : []),
      ...((title.match(/[:;]/g)?.length ?? 0) > 1 ? ["title has two colons or semicolons"] : []),
      ...(/\d/.test(title) ? [] : ["title has no number"]),
      ...over("deck", deck),
      ...(sentences(deck) > 1 ? ["deck is more than one sentence"] : []),
      ...(note === undefined
        ? []
        : [...over("note", note), ...(sentences(note) > 2 ? ["note is over two sentences"] : [])]),
    ];
  }
</script>

<script lang="ts" generics="T">
  import type { Snippet } from "svelte";
  import { KINDS, type Kind } from "./data";

  // Every section: one figure, with an eyebrow saying which half of the page it is in and where, a
  // title (one finding, a number in it), a deck saying what a mark is, its control, the chart, a
  // note of the one caveat it is misread without, and the table. When `load` is replaced (a new
  // pick), the last value stays, faded, until the new one is in.
  let {
    kind,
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
    /** Which half of the page: "About the data" or "Notable" in the eyebrow. None, no eyebrow. */
    kind?: Kind;
    /** Its place among the ten, 1 to 10, after the kind in the eyebrow. */
    position?: number;
    /** One sentence, one finding, at most 95 characters, no full stop. An h3. */
    title: string;
    /** One sentence, at most 200 characters: what a mark is and the unit. */
    deck: string;
    load: Promise<T>;
    /** What the section reads, for its placeholder and its error: "returns by quarter". */
    what: string;
    /** The chart's height with its key once drawn, held while it loads: "360px". */
    height: string;
    /** The one caveat without which the chart is misread, under it: two sentences, 250 characters. */
    note?: string;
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
  const stale = $derived(shown !== undefined && shown.load !== load);

  // In development only: the console says which of the page's rules the words break.
  $effect(() => {
    if (!import.meta.env.DEV) return;
    const found = faults(title, deck, note);
    if (found.length > 0) console.warn(`Frame "${title}": ${found.join("; ")}`);
  });
</script>

<section class="figure space-y-3" data-kind={kind} data-position={position}>
  <header>
    {#if kind !== undefined}
      <p class="font-chart pb-0.5 text-xs font-semibold tracking-wider text-secondary uppercase">
        {KINDS[kind]}{position === undefined ? "" : ` · ${String(position)}`}
      </p>
    {/if}
    <h3 class="text-lg font-semibold">{title}</h3>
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
