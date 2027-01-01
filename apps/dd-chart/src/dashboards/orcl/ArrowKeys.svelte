<script lang="ts" generics="T extends object">
  // The arrow keys of a chart: a layer over its box that takes focus and lets the pointer through,
  // and moves the choice the pointer makes. The marks stand in lines, rows or (`upright`) columns:
  // two arrows step along a line, the other two go to the nearest mark of the next. A time series is
  // one row.
  import TipRows, { type TipText } from "./TipRows.svelte";

  let {
    label,
    lines,
    upright = false,
    along = () => 0,
    at,
    choose,
    tip,
  }: {
    /** What the chart shows, and what the arrow keys do in it. */
    label: string;
    lines: readonly (readonly T[])[];
    upright?: boolean;
    /** How far along its line a mark is, in px; only a chart of several lines needs it. */
    along?: (mark: T) => number;
    /** The mark chosen, by pointer or key. */
    at: T | undefined;
    choose: (mark: T | undefined) => void;
    /** The tooltip of a mark, which a screen reader hears. */
    tip: (mark: T) => TipText;
  } = $props();

  /** The mark one `right` or `down` of the chosen one; with none chosen, the first or last of all. */
  function next(right: number, down: number): T | undefined {
    const [step, cross] = upright ? [down, right] : [right, down];
    const place = lines.findIndex((line) => at !== undefined && line.includes(at));
    const line = lines[place];
    if (at === undefined || line === undefined) {
      if (step === 0 && lines.length === 1) return undefined;
      return step + cross > 0 ? lines[0]?.[0] : lines.at(-1)?.at(-1);
    }
    if (step !== 0) return line[line.indexOf(at) + step];
    const from = along(at);
    const far = (mark: T): number => Math.abs(along(mark) - from);
    return lines[place + cross]?.toSorted((a, b) => far(a) - far(b))[0];
  }
  function onkeydown(e: KeyboardEvent) {
    // With Alt an arrow is the browser's own Back.
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const [right, down] =
      { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key] ?? [];
    const to = right === undefined || down === undefined ? undefined : next(right, down);
    if (to === undefined && (e.key !== "Escape" || at === undefined)) return;
    e.preventDefault();
    choose(to);
  }
</script>

<!-- role="application": a custom keyboard widget, which Svelte's lint does not count as one. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
  class="pointer-events-none absolute inset-0 outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink"
  role="application"
  aria-roledescription="chart"
  aria-label={label}
  tabindex="0"
  {onkeydown}
  onblur={() => {
    choose(undefined);
  }}
>
  <div class="sr-only" role="status">
    {#if at !== undefined}<TipRows {...tip(at)} />{/if}
  </div>
</div>
