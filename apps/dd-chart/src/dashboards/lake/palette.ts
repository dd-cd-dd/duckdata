/**
 * The lake's one hierarchy palette. Colour names the source, and nothing else: datasets within a
 * source share its colour and are told apart by position, outlines and labels. The layer is texture
 * (raw is hatched). Marks spanning sources (the lake, a layer) are neutral.
 */

import { ink, palette } from "../../palette";
import type { CssColor } from "../../palette";

export { ink as INK } from "../../palette";

export interface Paint {
  /** For areas. Black reads on every one; an area not outlined otherwise takes a thin ink outline.
   * Thin lines and bars are neutral instead: no fill reads as a line on the page. */
  readonly fill: CssColor;
  /** The raw layer: drawn with the HATCH texture over `fill`. */
  readonly raw: boolean;
}

const [blue, yellow, green, orange, cyan, red, purple] = palette.categorical;

/** The sources the lake holds today, on the palette's first four. Name a new one here to fix its colour. */
const SOURCE_FILLS: ReadonlyMap<string, CssColor> = new Map([
  ["bls", blue],
  ["fanniemae", yellow],
  ["ffiec", orange],
  ["fred", green],
]);
/** The rest of the palette, for sources not named above in alphabetical order; past these, neutral. */
const SPARE_FILLS: readonly CssColor[] = [cyan, red, purple];

/** Marks spanning sources: one light grey everywhere, so the key matches the charts. */
const NEUTRAL: CssColor = `color-mix(in srgb, ${ink.light} 70%, ${ink.primary})`;

/** The paint of any schema path (`["raw", "bls", "qcew"]`), given every source in the lake. */
export function paints(sources: readonly string[]): (path: readonly string[]) => Paint {
  const spare = sources.filter((source) => !SOURCE_FILLS.has(source)).sort();
  return ([layer, source]) => {
    const fill =
      source === undefined
        ? NEUTRAL
        : (SOURCE_FILLS.get(source) ?? SPARE_FILLS[spare.indexOf(source)] ?? NEUTRAL);
    return {
      fill,
      raw: layer === "raw",
    };
  };
}

/** A band under the pointer: its colour, paler, so black text on it only gains contrast. */
export const hoverFill = (fill: CssColor): CssColor =>
  `color-mix(in oklab, ${fill} 60%, ${ink.light})`;

const STRIPE = `color-mix(in srgb, ${ink.light} 50%, transparent)`;

/**
 * The raw layer's texture: half-white stripes, 2.5 px wide every 6 px at 45°, over the
 * mark's own fill. `url` is the SVG pattern the Dashboard defines once; `css` its twin for HTML.
 */
export const HATCH = {
  id: "lake-raw-hatch",
  url: "url(#lake-raw-hatch)",
  stripe: STRIPE,
  css: `repeating-linear-gradient(135deg, ${STRIPE} 0 2.5px, transparent 2.5px 6px)`,
} as const;
