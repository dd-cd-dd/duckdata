// Classes and placement every chart's markup shares.

/** The focus ring of every chart that takes the keyboard. */
export const FOCUS =
  "block outline-offset-2 focus-visible:outline-2 focus-visible:outline-[#191919]";

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures. */
export const TABLE = {
  head: "border-b border-[#c2c2c2]",
  row: "border-b border-[#e7e7e7]",
  th: "px-2 py-1.5 text-left font-medium",
  thNum: "px-2 py-1.5 text-right font-medium",
  td: "px-2 py-1",
  num: "px-2 py-1 text-right tabular-nums",
  /** A figure's share or base after it, in the secondary ink. */
  aside: "text-[#666]",
} as const;

/** One line of a tooltip: "Denial rate" · "14%"; a strong one is the figure the chart plots. */
export interface Fact {
  readonly label: string;
  readonly value: string;
  readonly strong?: boolean;
}

/** A tooltip beside a mark at `x` in a box `within` wide: to its right in the left half, else its left. */
export const beside = (x: number, within: number, gap = 12) =>
  x <= within / 2 ? { left: x + gap } : { right: within - x + gap };
