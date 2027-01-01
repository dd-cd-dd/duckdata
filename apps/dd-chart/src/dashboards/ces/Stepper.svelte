<script lang="ts" generics="T">
  import { getChartContext } from "layerchart";
  import { ARROWS } from "./keys";

  // Inside a LayerChart chart, its keyboard: a slider over `items` in order, whose arrow keys show
  // the tooltip the pointer does. It lies over the chart to outline it, and lets the pointer through.
  let {
    items,
    start,
    label,
    describe,
    rows = false,
  }: {
    items: readonly T[];
    /** What the first arrow shows, if not the first item. */
    start?: T;
    label: string;
    /** An item in words, for a screen reader. */
    describe: (item: T) => string;
    /** Up and down step too: the items are rows, from the top. */
    rows?: boolean;
  } = $props();

  const { tooltip } = getChartContext<T>();
  const at = $derived(items.findIndex((item) => item === tooltip.data));
  const first = $derived(start === undefined ? 0 : items.indexOf(start));

  function onkeydown(e: KeyboardEvent) {
    if (e.key === "Escape") tooltip.hide();
    const [down, right] = ARROWS[e.key] ?? [0, 0];
    const by = { Home: -items.length, End: items.length }[e.key] ?? (rows ? down + right : right);
    if (by === 0) return;
    e.preventDefault();
    const to = at < 0 && Math.abs(by) === 1 ? first : at + by;
    const data = items[Math.max(0, Math.min(items.length - 1, to))];
    if (data !== undefined) tooltip.show({ data });
  }
</script>

<div
  class="pointer-events-none absolute inset-0 outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  role="slider"
  tabindex="0"
  aria-label={label}
  aria-orientation={rows ? "vertical" : "horizontal"}
  aria-valuemin={1}
  aria-valuemax={items.length}
  aria-valuenow={(at < 0 ? first : at) + 1}
  aria-valuetext={items.slice(Math.max(0, at), at + 1).map(describe)[0] ?? "None chosen"}
  {onkeydown}
  onblur={() => {
    tooltip.hide();
  }}
></div>
