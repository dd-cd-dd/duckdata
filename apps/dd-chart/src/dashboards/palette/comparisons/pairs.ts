import { deltaE, lightness, type Hex } from "../colour";

/** A colour and what the charts call it: its place in the palette, "Page" or "Font". */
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
