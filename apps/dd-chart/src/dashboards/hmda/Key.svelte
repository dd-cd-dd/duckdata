<script lang="ts">
  // A colour key above a chart: a swatch shaped like the marks (a column's square, a dot, a line)
  // and the name, with what it counts on hover. A swatch has the marks' outline, as some colours are
  // nearly as light as the page; a `plain` line, in grey, has none.
  let {
    items,
    mark,
    label,
  }: {
    items: readonly {
      readonly label: string;
      readonly colour: string;
      readonly gloss?: string;
      readonly plain?: boolean;
    }[];
    mark: "square" | "dot" | "line";
    label: string;
  } = $props();
  const SHAPE = {
    square: "size-2.5 rounded-[2px] border border-ink",
    dot: "size-2.5 rounded-full border border-ink",
    line: "h-1 w-3.5 border-y border-ink",
  };
</script>

<ul class="font-chart flex flex-wrap gap-x-4 gap-y-1 text-xs" aria-label={label}>
  {#each items as item (item.label)}
    <li class="inline-flex items-center gap-1.5" title={item.gloss}>
      <span
        class="inline-block shrink-0 {item.plain ? 'h-0.5 w-3.5' : SHAPE[mark]}"
        style:background-color={item.colour}
      ></span>
      {item.label}
    </li>
  {/each}
</ul>
