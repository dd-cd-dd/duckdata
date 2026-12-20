// duckdata's own colours: charts in black ink on a grey olive ground, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { CssColor, Palette } from "./types";

/**
 * The stretch of each side of a dark-centred map, 15% to 80% of the way out, where its two hues are
 * told apart. Nearer the middle both are black, and at the ends both are nearly white. The middle is
 * then the dark grey between the two innermost stops, and any rise or fall shows which it is.
 */
const distinct = (stops: readonly CssColor[]): readonly CssColor[] => {
  const half = (stops.length - 1) / 2;
  const [inner, outer] = [Math.round(0.15 * half), Math.round(0.8 * half)];
  return stops.filter((_, i) => Math.abs(i - half) >= inner && Math.abs(i - half) <= outer);
};

export const duckdata: Palette = {
  chart_background: "#838773",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#007ee6", "#fed500", "#ff571a", "#72b756", "#cb62d6", "#01f7f0", "#f90170"],
  sequential: sequential(crameri.oslo),
  sequential_fallback: sequential(crameri.acton),
  diverging: diverging(distinct(crameri.berlin)),
  diverging_fallback: diverging(distinct(crameri.tofino)),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
