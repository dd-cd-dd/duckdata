import { change } from "../../palette";

// What the sections and charts share in how they look.

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures. */
export const TABLE = {
  head: "sticky top-0 border-b border-axis bg-page",
  row: "border-b border-hairline",
  th: "px-2 py-1.5 text-left font-medium whitespace-nowrap",
  thNum: "px-2 py-1.5 text-right font-medium whitespace-nowrap",
  td: "px-2 py-1.5",
  num: "px-2 py-1.5 text-right tabular-nums whitespace-nowrap",
} as const;

/** One line of a tooltip: "Jobs" · "1,234"; a strong one is the figure the chart plots. */
export interface Fact {
  readonly label: string;
  readonly value: string;
  readonly strong?: boolean;
}

/** A tooltip beside a point at `x` in a box `within` wide: right of it in the left half, else left. */
export const beside = (x: number, within: number, gap = 12) =>
  x <= within / 2 ? { left: x + gap } : { right: within - x + gap };

/**
 * Blue at −clamp through near white at 0 to green at +clamp, the ends held beyond: for marks on a
 * white field.
 */
export const diverging =
  (clamp: number) =>
  (value: number): string =>
    change((10 * value) / clamp);
