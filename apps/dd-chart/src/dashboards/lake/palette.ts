/**
 * The lake's one hierarchy palette. Hue names the source, lightness picks out the dataset within
 * it, and the layer is texture (raw is hatched), so a dataset keeps one fill in raw and in data.
 * Marks spanning sources (the lake, a layer) are neutral grey. Validated for a white surface: the
 * three source anchors at L 0.6 clear deutan and protan ΔE 8 pairwise, and each source's datasets
 * form an ordered lightness ramp.
 */

import { ink } from "../../palette";

export { ink as INK } from "../../palette";

export interface Paint {
  readonly fill: string;
  /** Label ink on `fill`: white when its OKLCH lightness is at most 0.70, else near-black. */
  readonly ink: "#ffffff" | "#191919";
  /** The raw layer: drawn with the HATCH texture over `fill`. */
  readonly raw: boolean;
}

/** OKLCH hues of the sources the lake holds today: bls blue, ffiec orange, fred green. */
const SOURCE_HUES: ReadonlyMap<string, number> = new Map([
  ["bls", 255],
  ["ffiec", 50],
  ["fred", 160],
]);
/** Hues handed in fixed order to sources not named above, alphabetically; past these, grey. */
const SPARE_HUES: readonly number[] = [305, 85, 0];

const CHROMA = 0.15;

/** OKLab to linear sRGB, unclamped, so out-of-gamut channels show up below 0 or above 1. */
function linear(L: number, a: number, b: number): readonly [number, number, number] {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

/** Linear sRGB channels to hex, clamped into gamut. */
function hex(rgb: readonly number[]): string {
  return `#${rgb
    .map((v) => {
      const x = Math.min(1, Math.max(0, v));
      const encoded = x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
      return Math.round(encoded * 255)
        .toString(16)
        .padStart(2, "0");
    })
    .join("")}`;
}

/** OKLCH to hex, lowering chroma in steps of 0.002 until the colour is inside sRGB. */
function oklchHex(L: number, C: number, h: number): string {
  let c = C;
  const [cos, sin] = [Math.cos((h * Math.PI) / 180), Math.sin((h * Math.PI) / 180)];
  while (c > 0 && linear(L, c * cos, c * sin).some((v) => v < 0 || v > 1)) c -= 0.002;
  c = Math.max(c, 0);
  return hex(linear(L, c * cos, c * sin));
}

/** Hex to OKLab [L, a, b]. */
function oklab(color: string): readonly [number, number, number] {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((i) => {
    const v = parseInt(color.slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

const MIXED: Paint = { fill: ink.mixed, ink: "#191919", raw: false };

/**
 * The paint of any schema path, given the schema paths of every dataset in the lake
 * (`["raw", "bls", "qcew"]`). A table takes its dataset's path. The lake and a layer are neutral
 * grey; a source is its hue's anchor, OKLCH(0.6, 0.15, hue); a dataset steps lightness within its
 * source's hue, over the union of that source's datasets in every layer, so it has one fill in raw
 * and in data. Sources not in SOURCE_HUES take SPARE_HUES alphabetically, then grey.
 */
export function paints(
  datasets: readonly (readonly string[])[],
): (path: readonly string[]) => Paint {
  const bySource = new Map<string, Set<string>>();
  for (const path of datasets) {
    const [, source] = path;
    if (source === undefined || path.length < 3) continue;
    bySource.set(source, (bySource.get(source) ?? new Set<string>()).add(path.slice(2).join(".")));
  }
  const known = new Map<string, Paint>();
  return (path) => {
    const key = path.join("\u0000");
    const cached = known.get(key);
    if (cached !== undefined) return cached;
    const [layer = "", source] = path;
    let paint: Paint;
    if (source === undefined) paint = { ...MIXED, raw: layer === "raw" };
    else {
      const spare = [...new Set([...bySource.keys(), source])]
        .filter((s) => !SOURCE_HUES.has(s))
        .sort();
      const hue = SOURCE_HUES.get(source) ?? SPARE_HUES[spare.indexOf(source)];
      let L = 0.6;
      if (path.length >= 3) {
        const dataset = path.slice(2).join(".");
        const list = [...new Set([...(bySource.get(source) ?? []), dataset])].sort();
        const n = list.length;
        const span = Math.min(0.33, 0.11 * (n - 1));
        if (n > 1) L = 0.6 - span / 2 + (list.indexOf(dataset) * span) / (n - 1);
      }
      // Past the named and spare hues a source is neutral grey at the same lightness.
      const fill = hue === undefined ? oklchHex(L, 0, 0) : oklchHex(L, CHROMA, hue);
      paint = { fill, ink: L <= 0.7 ? "#ffffff" : "#191919", raw: layer === "raw" };
    }
    known.set(key, paint);
    return paint;
  };
}

export type TintLevel = "lake" | "layer" | "source" | "dataset" | "table" | "column";

/** How much of the node's colour a tint keeps, by level; hover keeps 0.12 more. */
const TINT_SHARE: Readonly<Record<TintLevel, number>> = {
  lake: 0.3,
  layer: 0.22,
  source: 0.5,
  dataset: 0.38,
  table: 0.27,
  column: 0.16,
};
const tints = new Map<string, { readonly fill: string; readonly hover: string }>();

/**
 * A text-bearing surface in a node's colour: `fill` mixed with white in OKLab, keeping the level's
 * share of the colour (`hover` keeps 0.12 more). Text on a tint is #191919, secondary #4d4d4d.
 */
export function tint(
  fill: string,
  level: TintLevel,
): { readonly fill: string; readonly hover: string } {
  const key = `${fill} ${level}`;
  const known = tints.get(key);
  if (known !== undefined) return known;
  const [L, a, b] = oklab(fill);
  // White is OKLab (1, 0, 0).
  const mix = (share: number): string => hex(linear(1 + (L - 1) * share, a * share, b * share));
  const share = TINT_SHARE[level];
  const result = { fill: mix(share), hover: mix(share + 0.12) };
  tints.set(key, result);
  return result;
}

/**
 * The raw layer's texture: white stripes 2.5 px wide every 6 px at 45°, at 0.45 opacity, over the
 * mark's own fill. `url` is the SVG pattern the Dashboard defines once; `css` its twin for HTML.
 */
export const HATCH = {
  id: "lake-raw-hatch",
  url: "url(#lake-raw-hatch)",
  css: "repeating-linear-gradient(135deg, rgb(255 255 255 / 0.45) 0 2.5px, transparent 2.5px 6px)",
} as const;

/** The opacity of out-of-focus context marks. */
export const FADE = 0.18;
