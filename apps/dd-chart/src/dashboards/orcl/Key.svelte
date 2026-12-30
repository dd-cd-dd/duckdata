<script lang="ts">
  // A colour key above a chart: a swatch shaped like the marks (a column's square, a dot, a line)
  // and the name, with what it counts on hover.
  let {
    items,
    mark = "square",
    label,
  }: {
    items: readonly {
      readonly label: string;
      readonly colour: string;
      readonly gloss?: string;
    }[];
    mark?: "square" | "dot" | "line";
    /** What the colours tell apart, for a screen reader: "Outcome of the return". */
    label: string;
  } = $props();
  const SHAPE = {
    square: "size-2.5 rounded-[2px]",
    dot: "size-2.5 rounded-full",
    line: "h-0.5 w-3.5",
  };
</script>

<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label={label}>
  {#each items as item (item.label)}
    <li class="inline-flex items-center gap-1.5" title={item.gloss}>
      <span class="inline-block shrink-0 {SHAPE[mark]}" style:background-color={item.colour}></span>
      {item.label}
    </li>
  {/each}
</ul>
