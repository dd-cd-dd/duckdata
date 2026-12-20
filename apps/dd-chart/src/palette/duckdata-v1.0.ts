// duckdata's third colours, kept as v1.0: those of v1.1, but for oslo as its sequential ramp and corkO
// as its cyclic one.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { PaletteWithFallbacks } from "./types";

export const duckdataV10: PaletteWithFallbacks = {
  figure_background: "#fbeeeb",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#55adf2", "#f6f504", "#6dbb69", "#f5911c", "#2cf4f2", "#e96664", "#c58fe8"],
  sequential: sequential(crameri.oslo, 1.5),
  sequential_fallback: sequential(crameri.acton, 2.5),
  diverging: diverging(crameri.cork, 2),
  diverging_fallback: diverging(crameri.tofino, 1.25),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.corkO),
};
