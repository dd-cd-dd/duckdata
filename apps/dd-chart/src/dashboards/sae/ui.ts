import { change } from "../../palette";

// What the sections and charts share in how they look.

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures. */
export const TABLE = {
  head: "sticky top-0 border-b border-axis bg-surface",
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

/** Where a diverging() scale and its key stop, in multiples of its `clear`: below 0, then above. */
export type Ends = readonly [low: number, high: number];
/** Past the clearest colours, to tell large values apart, but short of black. */
export const TAILS: Ends = [-1.5, 1.5];

/**
 * Near white at 0 to the clearest blue at −clear and the clearest green at +clear, for marks on a
 * white field. An end past ±1 goes on darkening to there; the ends' colours are held beyond.
 */
export const diverging =
  (clear: number, [low, high]: Ends = [-1, 1]) =>
  (value: number): string =>
    change(Math.max(low, Math.min(high, value / clear)));
