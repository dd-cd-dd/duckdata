// duckdata's own colours: charts in black ink on a grey olive ground, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { Palette } from "./types";

export const duckdata: Palette = {
  chart_background: "#838773",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#007ee6", "#fed500", "#ff571a", "#72b756", "#cb62d6", "#01f7f0", "#f90170"],
  sequential: sequential(crameri.oslo),
  sequential_fallback: sequential(crameri.acton),
  diverging: diverging(crameri.berlin),
  diverging_fallback: diverging(crameri.tofino),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
