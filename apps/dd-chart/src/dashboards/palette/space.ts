import chroma from "chroma-js";
import iwanthue from "iwanthue";
import { parseHex, seven, type Hex, type Seven } from "./colour";

/** The three axes iwanthue restricts a palette on: hue, chroma and lightness of CIE LCh(ab). */
export type Axis = "h" | "c" | "l";
/** The least and greatest value allowed on each axis. A hue range may wrap: [330, 20] crosses 0. */
export type Space = Readonly<Record<Axis, readonly [min: number, max: number]>>;

/** iwanthue's slider ends; 134 is past the most vivid colour a screen shows, so it restricts nothing. */
export const LIMIT: Readonly<Record<Axis, number>> = { h: 360, c: 134, l: 100 };
/** Holds all seven colours of the duckdata palette, and leaves out the near black and near white. */
export const START: Space = { h: [0, 360], c: [0, 134], l: [50, 90] };

interface Preset {
  readonly name: string;
  readonly space: Space;
  /** The preset also ticks "Improve for the colorblind". */
  readonly colorblind: boolean;
}

/** This page's starting point, then the presets of medialab.github.io/iwanthue in its order and groups. */
export const PRESETS: readonly { readonly label: string; readonly presets: readonly Preset[] }[] = [
  {
    label: "General",
    presets: [
      { name: "Lightness 50 to 90 only", space: START, colorblind: false },
      ...preset("Lightness 60 to 90 only", 0, 360, 0, 134, 60, 90),
      ...preset("All colors", 0, 360, 0, 100, 0, 100),
      ...preset("iwanthue's default", 0, 360, 30, 80, 35, 80),
      ...preset("Colorblind friendly", 0, 360, 40, 70, 15, 85, true),
      ...preset("Fancy (light background)", 0, 360, 15, 40, 70, 100),
      ...preset("Fancy (dark background)", 0, 360, 8, 40, 7, 40),
    ],
  },
  {
    label: "Styles",
    presets: [
      ...preset("Shades", 0, 240, 0, 15, 0, 100),
      ...preset("Tarnish", 0, 360, 0, 15, 30, 70),
      ...preset("Pastel", 0, 360, 0, 30, 70, 100),
      ...preset("Pimp", 0, 360, 30, 100, 25, 70),
      ...preset("Intense", 0, 360, 20, 100, 15, 80),
      ...preset("Fluo", 0, 300, 35, 100, 75, 100),
    ],
  },
  {
    label: "Hues",
    presets: [
      ...preset("Red Roses", 330, 20, 10, 100, 35, 100),
      ...preset("Ochre Sand", 20, 60, 20, 50, 35, 100),
      ...preset("Yellow Lime", 60, 90, 10, 100, 35, 100),
      ...preset("Green Mint", 90, 150, 10, 100, 35, 100),
      ...preset("Ice Cube", 150, 200, 0, 100, 35, 100),
      ...preset("Blue Ocean", 220, 260, 8, 80, 0, 50),
      ...preset("Indigo Night", 260, 290, 40, 100, 35, 100),
      ...preset("Purple Wine", 290, 330, 0, 100, 0, 40),
    ],
  },
];

function preset(
  name: string,
  hmin: number,
  hmax: number,
  cmin: number,
  cmax: number,
  lmin: number,
  lmax: number,
  colorblind = false,
): [Preset] {
  return [{ name, space: { h: [hmin, hmax], c: [cmin, cmax], l: [lmin, lmax] }, colorblind }];
}

type Lab = readonly [l: number, a: number, b: number];

/** A displayable colour of the space's grid. */
export interface Sample {
  readonly hex: Hex;
  readonly lab: Lab;
  readonly h: number;
  readonly c: number;
  readonly l: number;
}

function grid(lightnessStep: number, abStep: number): readonly Sample[] {
  const out = new Map<Hex, Sample>();
  const reach = Math.floor(100 / abStep) * abStep;
  for (let l = 0; l <= 100; l += lightnessStep)
    for (let a = -reach; a <= reach; a += abStep)
      for (let b = -reach; b <= reach; b += abStep) {
        const colour = chroma.lab(l, a, b);
        const hex = colour.clipped() ? undefined : parseHex(colour.hex());
        if (hex === undefined || out.has(hex)) continue;
        const h = ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360;
        out.set(hex, { hex, lab: [l, a, b], h, c: Math.hypot(a, b), l });
      }
  return [...out.values()];
}

/** The colours the page's map of the space is drawn from, on iwanthue's own grid for it. */
const SAMPLES = grid(3, 8);
/** The grid the iwanthue package clusters on: a space that holds none of it has no palette. */
const CLUSTERED = grid(5, 10);

function within(samples: readonly Sample[], { h, c, l }: Space): readonly Sample[] {
  return samples.filter(
    (s) =>
      (h[0] < h[1] ? s.h >= h[0] && s.h <= h[1] : s.h >= h[0] || s.h <= h[1]) &&
      s.c >= c[0] &&
      s.c <= c[1] &&
      s.l >= l[0] &&
      s.l <= l[1],
  );
}

export const samplesIn = (space: Space): readonly Sample[] => within(SAMPLES, space);

/** Whether seven colours can be made: iwanthue never returns from a space without any. */
export const holdsSeven = (space: Space): boolean => within(CLUSTERED, space).length >= 7;

export interface Search {
  /** Soft or hard, as iwanthue's page names them. */
  readonly clustering?: "k-means" | "force-vector";
  /** Distances that also count how the pair looks to colour-blind eyes. */
  readonly colorblind?: boolean;
  readonly seed?: number;
}

/**
 * Seven colours of the space, `locked` ones first and unchanged, the others spread around them.
 * The settings are those of iwanthue's page: 50 steps, normal precision.
 */
export function generate(
  { h, c, l }: Space,
  locked: readonly Hex[],
  { clustering = "k-means", colorblind = false, seed }: Search,
): Seven<Hex> {
  const made = iwanthue(7, {
    colorSpace: [...h, ...c, ...l],
    clustering,
    distance: colorblind ? "compromise" : "euclidean",
    quality: 50,
    seed: seed ?? null,
    ...(locked.length > 0 ? { originalColorsToExpand: [...locked] } : {}),
  });
  return seven(
    [...locked, ...made.slice(locked.length)].map((text) => {
      const hex = parseHex(text);
      if (hex === undefined) throw new Error(`iwanthue returned ${text}`);
      return hex;
    }),
  );
}
