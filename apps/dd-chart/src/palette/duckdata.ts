// duckdata's own colours: black on pale yellow, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { Palette } from "./types";

export const duckdata: Palette = {
  page_background: "#f6ffce",
  marker_color: "black",
  font_color: "black",
  categorical: ["#007ee6", "#fed500", "#ff571a", "#72b756", "#cb62d6", "#01f7f0", "#f90170"],
  sequential: sequential(crameri.oslo),
  sequential_fallback: sequential(crameri.acton),
  diverging: diverging(crameri.berlin),
  diverging_fallback: diverging(crameri.tofino),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
