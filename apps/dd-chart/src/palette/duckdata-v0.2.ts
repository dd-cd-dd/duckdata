// duckdata's second colours, kept as v0.2: the hues of v1.0 in its order, but for a pink sixth, and
// more vivid, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { PaletteWithFallbacks } from "./types";

export const duckdataV02: PaletteWithFallbacks = {
  figure_background: "#fff6f3",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#00b0ff", "#ffdf00", "#81de4a", "#ff5900", "#05e9dc", "#ff4c87", "#d59fff"],
  sequential: sequential(crameri.oslo, 1.5),
  sequential_fallback: sequential(crameri.acton, 2.5),
  diverging: diverging(crameri.cork, 2),
  diverging_fallback: diverging(crameri.tofino, 1.25),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.corkO),
};
