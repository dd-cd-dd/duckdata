import { deltaE, type Hex } from "../../palette/colour";
import { exceeds, type Limits } from "./search";
import type { Settings } from "./solve";

// What a palette measures, worked out from its "#rrggbb" and apart from the search's own figures.

/** What the section opens with. */
export const STARTING: Settings = { h: 2, c: 2, l: 5, fromPage: 30, apart: 25 };

export const NAMES: Readonly<Record<keyof Settings, string>> = {
  h: "Hue",
  c: "Chroma",
  l: "Lightness",
  fromPage: "From the background",
  apart: "Between two colours",
};

/** This close to a limit, in CIEDE2000, a distance counts as at it. */
const TIGHT = 0.1;

export interface Distance {
  readonly value: number;
  /** Against its limit. */
  readonly state: "broken" | "tight" | "clear";
}

export interface Standing {
  readonly page: Hex;
  readonly colours: readonly {
    readonly hex: Hex;
    readonly fromPage: Distance;
    /** The nearest other colour, by its place. */
    readonly nearest: Distance & { readonly to: number };
  }[];
  /** Every two colours once, by their places, the closest first. */
  readonly pairs: readonly (Distance & { readonly a: number; readonly b: number })[];
  /** The mean squared distance to the background. */
  readonly mean: number;
}

export function standing(page: Hex, colours: readonly Hex[], limits: Limits): Standing {
  const against = (value: number, limit: number): Distance => ({
    value,
    state: !exceeds(value, limit) ? "broken" : value - limit < TIGHT ? "tight" : "clear",
  });
  const pairs = colours
    .flatMap((one, b) =>
      colours
        .slice(0, b)
        .map((other, a) => ({ a, b, ...against(deltaE(one, other), limits.apart) })),
    )
    .toSorted((x, y) => x.value - y.value);
  return {
    page,
    pairs,
    colours: colours.map((hex, i) => {
      const pair = pairs.find(({ a, b }) => a === i || b === i);
      return {
        hex,
        fromPage: against(deltaE(hex, page), limits.fromPage),
        nearest: {
          to: pair === undefined ? i : pair.a === i ? pair.b : pair.a,
          value: pair?.value ?? Infinity,
          state: pair?.state ?? "clear",
        },
      };
    }),
    mean: colours.reduce((sum, hex) => sum + deltaE(hex, page) ** 2, 0) / colours.length,
  };
}
