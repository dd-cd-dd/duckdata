// duckdata's first colours, kept as v0.1: charts in black ink on a grey olive background, with Crameri's
// ramps. duckdata.ts has the same hues in another order: its third is green and its fourth orange.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { PaletteWithFallbacks } from "./types";

export const duckdataV01: PaletteWithFallbacks = {
  figure_background: "#838773",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#007ee6", "#fed500", "#ff571a", "#72b756", "#cb62d6", "#01f7f0", "#f90170"],
  sequential: sequential(crameri.oslo, 1.5),
  sequential_fallback: sequential(crameri.acton, 2.5),
  diverging: diverging(crameri.cork, 2),
  diverging_fallback: diverging(crameri.tofino, 1.25),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.corkO),
};
