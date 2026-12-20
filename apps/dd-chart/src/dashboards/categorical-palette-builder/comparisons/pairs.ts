import { averageFrom, deltaE, lightness, type Hex } from "../../palette/colour";

/** A colour and what the charts call it: its place in the palette. */
export interface Named {
  readonly name: string;
  readonly hex: Hex;
}

export interface Pair {
  readonly a: Named;
  readonly b: Named;
  /** CIEDE2000. */
  readonly distance: number;
  /** The difference in L*, whichever is lighter. */
  readonly lightness: number;
}

export const named = (colours: readonly Hex[]): Named[] =>
  colours.map((hex, i) => ({ name: String(i + 1), hex }));

/** Every two of the colours once, the earlier one first. */
export const pairsOf = (colours: readonly Named[]): Pair[] =>
  colours.flatMap((b, i) =>
    colours.slice(0, i).map((a) => ({
      a,
      b,
      distance: deltaE(a.hex, b.hex),
      lightness: Math.abs(lightness(a.hex) - lightness(b.hex)),
    })),
  );

/** The pair hardest to tell apart. */
export const closest = (pairs: readonly Pair[]): Pair | undefined =>
  pairs.reduce<Pair | undefined>(
    (worst, pair) => (worst === undefined || pair.distance < worst.distance ? pair : worst),
    undefined,
  );

/** How far a colour stands from the colours it is shown with and from what is behind it. */
export interface Standing extends Named {
  /** Mean CIEDE2000 to each of the other colours. */
  readonly average: number;
  /** CIEDE2000 to the figure background. */
  readonly fromPage: number;
}

export const standingsOf = (colours: readonly Named[], page: Hex): Standing[] =>
  colours.map((colour) => ({
    ...colour,
    average: averageFrom(
      colour.hex,
      colours.filter((c) => c !== colour).map((c) => c.hex),
    ),
    fromPage: deltaE(colour.hex, page),
  }));

export const mean = (values: readonly number[]): number =>
  values.reduce((sum, value) => sum + value, 0) / Math.max(1, values.length);
