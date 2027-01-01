/**
 * The lake's one hierarchy palette. Colour names the source, and nothing else: datasets within a
 * source share its colour and are told apart by position, gaps and labels. The layer is texture
 * (raw is hatched). Marks spanning sources (the lake, a layer) are neutral.
 */

import { ink, palette } from "../../palette";
import type { CssColor } from "../../palette";

export { ink as INK } from "../../palette";

export interface Paint {
  /** For areas. Black reads on every one. Thin lines and bars are neutral instead: not every
   * fill reads as a line on the background. */
  readonly fill: CssColor;
  /** The raw layer: drawn with the HATCH texture over `fill`. */
  readonly raw: boolean;
}

const [blue, orange, pink, red, green, yellow, cyan] = palette.categorical;

/** Every source by name, so a new one never repaints another: it is neutral until named here. */
const SOURCE_FILLS: ReadonlyMap<string | undefined, CssColor> = new Map([
  ["bls", blue],
  ["fanniemae", pink],
  ["ffiec", orange],
  ["fred", green],
  ["gleif", red],
  ["orcl", yellow],
  ["ukec", cyan],
]);

/** Marks spanning sources: one light grey everywhere, so the key matches the charts. */
const NEUTRAL: CssColor = `color-mix(in srgb, ${ink.light} 70%, ${palette.marker_color})`;

/** The paint of any schema path: `["raw", "bls", "qcew"]`, or [] for the lake. */
export const paintOf = ([layer, source]: readonly string[]): Paint => ({
  fill: SOURCE_FILLS.get(source) ?? NEUTRAL,
  raw: layer === "raw",
});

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
