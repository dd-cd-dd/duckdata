// Classes and placement every chart's markup shares.

/** The focus ring of every chart that takes the keyboard. */
export const FOCUS = "block outline-offset-2 focus-visible:outline-2 focus-visible:outline-ink";

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures. */
export const TABLE = {
  head: "border-b border-axis",
  row: "border-b border-hairline",
  th: "px-2 py-1.5 text-left font-medium",
  thNum: "px-2 py-1.5 text-right font-medium",
  td: "px-2 py-1",
  num: "px-2 py-1 text-right tabular-nums",
  /** A figure's share or base after it, in the secondary ink. */
  aside: "text-secondary",
} as const;

/** One line of a tooltip: "Denial rate" · "14%"; a strong one is the figure the chart plots. */
export interface Fact {
  readonly label: string;
  readonly value: string;
  readonly strong?: boolean;
  /** The mark's colour, as a swatch before the label. */
  readonly colour?: string;
  /** The value's share or base after it, in the secondary ink. */
  readonly aside?: string;
}

/** A tooltip beside a mark at `x` in a box `within` wide: to its right in the left half, else its left. */
export const beside = (x: number, within: number, gap = 12) =>
  x <= within / 2 ? { left: x + gap } : { right: within - x + gap };

/**
 * The pointer's handlers of a chart: `read` on a move and on a tap, `clear` when a mouse leaves or
 * the focus does. What a finger picked stays until it picks again.
 */
export const pointing = (
  clear: () => void,
  read: (e: PointerEvent & { currentTarget: SVGSVGElement }) => void = () => undefined,
) => ({
  onpointerdown: read,
  onpointermove: read,
  onpointerleave: (e: PointerEvent) => {
    if (e.pointerType === "mouse") clear();
  },
  onblur: clear,
});
