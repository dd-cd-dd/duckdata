/**
 * The lake's one hierarchy palette. Colour names the source, and nothing else: datasets within a
 * source share its colour and are told apart by position, outlines and labels. The layer is texture
 * (raw is hatched). Marks spanning sources (the lake, a layer) are neutral.
 */

import { ink, palette } from "../../palette";
import type { CssColor } from "../../palette";
import type { Level } from "./hierarchy";

export { ink as INK } from "../../palette";

export interface Paint {
  /** For areas. Black reads on every one; an area not outlined otherwise takes a thin ink outline. */
  readonly fill: CssColor;
  /** For thin lines and bars: `fill`, or neutral where `fill` is too pale to read as a line. */
  readonly line: CssColor;
  /** The raw layer: drawn with the HATCH texture over `fill`. */
  readonly raw: boolean;
}

const [blue, yellow, orange, green, purple, cyan, pink] = palette.categorical;

/** The sources the lake holds today. Name a new one here to fix its colour. */
const SOURCE_FILLS: ReadonlyMap<string, CssColor> = new Map([
  ["bls", blue],
  ["fanniemae", purple],
  ["ffiec", orange],
  ["fred", green],
]);
/** For sources not named above, in alphabetical order; past these, neutral. */
const SPARE_FILLS: readonly CssColor[] = [pink, cyan, yellow];

/** The paint of any schema path (`["raw", "bls", "qcew"]`), given every source in the lake. */
export function paints(sources: readonly string[]): (path: readonly string[]) => Paint {
  const spare = sources.filter((source) => !SOURCE_FILLS.has(source)).sort();
  return ([layer, source]) => {
    const fill =
      source === undefined
        ? ink.mixed
        : (SOURCE_FILLS.get(source) ?? SPARE_FILLS[spare.indexOf(source)] ?? ink.mixed);
    return {
      fill,
      line: fill === yellow || fill === cyan ? ink.mixed : fill,
      raw: layer === "raw",
    };
  };
}

export type TintLevel = Level | "column";

/** The percentage of the node's colour a tint keeps, by level. */
const TINT_SHARE: Readonly<Record<TintLevel, number>> = {
  lake: 50,
  layer: 40,
  source: 65,
  dataset: 50,
  table: 40,
  column: 30,
};

/** A text-bearing surface: a node's colour mixed into the page, `hover` 10 points stronger. */
export function tint(
  fill: CssColor,
  level: TintLevel,
): { readonly fill: CssColor; readonly hover: CssColor } {
  const mix = (share: number): CssColor =>
    `color-mix(in oklab, ${fill} ${String(share)}%, ${ink.surface})`;
  return { fill: mix(TINT_SHARE[level]), hover: mix(TINT_SHARE[level] + 10) };
}

const STRIPE = `color-mix(in srgb, ${ink.surface} 50%, transparent)`;

/**
 * The raw layer's texture: stripes of the page's colour, 2.5 px wide every 6 px at 45°, over the
 * mark's own fill. `url` is the SVG pattern the Dashboard defines once; `css` its twin for HTML.
 */
export const HATCH = {
  id: "lake-raw-hatch",
  url: "url(#lake-raw-hatch)",
  stripe: STRIPE,
  css: `repeating-linear-gradient(135deg, ${STRIPE} 0 2.5px, transparent 2.5px 6px)`,
} as const;

/** The opacity of out-of-focus context marks. */
export const FADE = 0.18;
