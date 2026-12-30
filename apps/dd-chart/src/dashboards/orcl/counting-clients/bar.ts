import { ink } from "../../../palette";

/** One horizontal bar of a group that shares an axis: what `Bars.svelte` draws. */
export interface Bar {
  readonly id: string;
  readonly label: string;
  /** A few words under the label, or after it where labels stand above the bars; "" for none. */
  readonly mark: string;
  readonly value: number;
  /** The bar's colour: its fill and outline, the stripes of a hatched bar, the outline of a hollow one. */
  readonly colour: string;
  /**
   * How the whole bar is filled. Neither of the two that are not solid is told apart by lightness,
   * which a dark figure turns round: `hatched` is a count by a rule of the chart's own, `hollow` the
   * same count of something that lacks a thing its label names.
   */
  readonly texture: Texture;
  /** The value of the bar above where this one is a step down from it, drawn as a dashed end; else `value`. */
  readonly above: number;
  /** Wordings of the step, the longest first, written in the gap above the bar; none for no words. */
  readonly note: readonly string[];
}
export type Texture = "solid" | "hatched" | "hollow";
/** Room right of the plot for the value at the end of the longest bar. */
export const RIGHT = 52;
/** A hatch: stripes 2 px wide every 5 px at 45°, as the SVG pattern of `Bars.svelte` draws them. */
export const HATCH = { period: 5, stripe: 2, ground: ink.wash } as const;
/** The same hatch as a CSS background, for a key's swatch. */
export const hatchCss = (colour: string): string =>
  `repeating-linear-gradient(45deg, ${colour} 0 ${String(HATCH.stripe)}px, ${HATCH.ground} ${String(HATCH.stripe)}px ${String(HATCH.period)}px)`;
