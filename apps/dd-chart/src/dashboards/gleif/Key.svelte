<script module lang="ts">
  /**
   * The shape of a swatch, as its marks are drawn: a filled square (a column, a cell, a tile), a
   * dot, a line, a hollow ring, or an outlined empty square (a track with nothing in it, whose
   * colour is its outline's).
   */
  type KeyMark = "square" | "dot" | "line" | "ring" | "empty";
  export interface KeyItem {
    /** Two or three words. */
    readonly label: string;
    readonly colour: string;
    /** A longer meaning, shown under the key on hover, on focus and on a tap. */
    readonly gloss?: string;
    /** This item's shape, where the key mixes shapes. */
    readonly mark?: KeyMark;
  }
</script>

<script lang="ts">
  // A colour key above a chart, in one row: at most four items, each a swatch shaped like its marks
  // and two or three words, with a longer meaning that opens under the row on hover, focus or a
  // tap (so a finger can read it too). No prose follows it.
  let {
    items,
    mark = "square",
    label,
  }: {
    items: readonly KeyItem[];
    /** The shape of every item that names none of its own. */
    mark?: KeyMark;
    /** What the colours tell apart, for a screen reader: "Kind of entity". */
    label: string;
  } = $props();
  const SHAPE = {
    square: "size-2.5 rounded-[2px]",
    dot: "size-2.5 rounded-full",
    line: "h-0.5 w-3.5",
    ring: "size-2.5 rounded-full border-2 bg-transparent!",
    empty: "size-2.5 rounded-[2px] border bg-transparent!",
  } as const satisfies Record<KeyMark, string>;
</script>

<!-- The row is the anchor of a gloss, so one opened near the right edge cannot run off the page. -->
<ul class="font-chart relative flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label={label}>
  {#each items as { label: name, colour, gloss, mark: own } (name)}
    <!-- With a gloss it takes focus, so a tap or the Tab key opens that as a pointer does. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <li
      class={[
        "inline-flex items-center gap-1.5",
        gloss !== undefined && "gloss cursor-help rounded-sm",
      ]}
      tabindex={gloss === undefined ? undefined : 0}
    >
      <span
        class="inline-block shrink-0 {SHAPE[own ?? mark]}"
        style:background-color={colour}
        style:border-color={colour}
      ></span>
      {#if gloss === undefined}
        {name}
      {:else}
        <span class="underline decoration-dotted underline-offset-2">{name}</span>
        <span
          class="on-white pointer-events-none absolute top-full left-0 z-10 mt-1 w-max max-w-full rounded border border-hairline px-2.5 py-2 sm:max-w-96"
          >{gloss}</span
        >
      {/if}
    </li>
  {/each}
</ul>

<style>
  @layer components {
    .gloss > :last-child {
      display: none;
    }
    .gloss:is(:hover, :focus) > :last-child {
      display: block;
    }
  }
</style>
