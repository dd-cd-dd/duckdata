<script module lang="ts">
  export interface KeyItem {
    /** Two or three words. */
    readonly label: string;
    readonly colour: string;
    /** A longer meaning, shown under the key on hover, on focus and on a tap. */
    readonly gloss?: string;
    /** The shape of its marks, where the key mixes shapes. */
    readonly mark?: keyof typeof SHAPE;
  }
  /** Swatches as the marks are drawn; "empty" is a cell or a track with nothing in it. */
  const SHAPE = {
    square: "size-2.5 rounded-[2px]",
    dot: "size-2.5 rounded-full",
    line: "h-0.5 w-3.5",
    ring: "size-2.5 rounded-full border-2 bg-transparent!",
    empty: "size-2.5 rounded-[2px] border bg-transparent!",
  } as const;
</script>

<script lang="ts">
  let {
    items,
    mark = "square",
    label,
  }: {
    items: readonly KeyItem[];
    /** The shape of every item that names none of its own. */
    mark?: keyof typeof SHAPE;
    /** What the colours tell apart, for a screen reader: "Outcome of the return". */
    label: string;
  } = $props();
</script>

<!-- The row is the anchor of a gloss, so one opened near the right edge cannot run off the page. -->
<ul class="font-chart relative flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label={label}>
  {#each items as item (item.label)}
    <!-- A glossed item takes focus, so a tap or the Tab key opens its gloss as a pointer does. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <li
      class={["inline-flex items-center gap-1.5 rounded-sm", item.gloss && "gloss cursor-help"]}
      tabindex={item.gloss === undefined ? undefined : 0}
    >
      <span
        class="inline-block shrink-0 {SHAPE[item.mark ?? mark]}"
        style:background-color={item.colour}
        style:border-color={item.colour}
      ></span>
      <span class={item.gloss && "underline decoration-dotted underline-offset-2"}
        >{item.label}</span
      >
      {#if item.gloss !== undefined}
        <span
          class="on-white pointer-events-none absolute top-full left-0 z-10 mt-1 w-max max-w-full rounded border border-hairline px-2.5 py-2 sm:max-w-96"
          >{item.gloss}</span
        >
      {/if}
    </li>
  {/each}
</ul>

<style>
  @layer components {
    .gloss:not(:hover, :focus) > :last-child {
      display: none;
    }
  }
</style>
