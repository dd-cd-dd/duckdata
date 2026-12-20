// duckdata's own colours, v1.0: charts in black ink on a pale pink ground, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { Palette } from "./types";

export const duckdata: Palette = {
  chart_background: "#fbeeeb",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#55adf2", "#f6f504", "#6dbb69", "#f5911c", "#2cf4f2", "#e96664", "#c58fe8"],
  sequential: sequential(crameri.oslo),
  sequential_fallback: sequential(crameri.acton),
  diverging: diverging(crameri.cork),
  diverging_fallback: diverging(crameri.tofino),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
