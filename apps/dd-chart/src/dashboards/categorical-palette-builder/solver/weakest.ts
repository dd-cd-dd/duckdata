import { averageFrom, deltaE, type Hex } from "../../palette/colour";
import type { Swatch } from "../../palette/palette.svelte";

/** A swatch and what it is hardest to tell from. */
export interface Weakness {
  readonly swatch: Swatch;
  readonly nearest: Swatch | "the background" | "font & marker";
  readonly distance: number;
}

/**
 * The colour of the palette most in need of another: the one with the least CIEDE2000 distance to
 * any of the others, the background or the ink. The two of the closest pair are equally far from each
 * other: of those it is the one with the smaller average distance to the rest, which the palette
 * misses less. Only those in `among` can be it, but against all.
 */
export function weakest(
  among: readonly Swatch[],
  all: readonly Swatch[],
  page: Hex,
  ink: Hex,
): Weakness | undefined {
  const [first] = among
    .map((swatch) => {
      const others = all.filter((s) => s.id !== swatch.id);
      const average = averageFrom(
        swatch.hex,
        others.map((s) => s.hex),
      );
      const to = (nearest: Weakness["nearest"], hex: Hex) => ({
        swatch,
        nearest,
        distance: deltaE(swatch.hex, hex),
        average,
      });
      return [
        ...others.map((s) => to(s, s.hex)),
        to("the background", page),
        to("font & marker", ink),
      ];
    })
    .flat()
    .toSorted((a, b) =>
      Math.abs(a.distance - b.distance) > 1e-9 ? a.distance - b.distance : a.average - b.average,
    );
  return first;
}
