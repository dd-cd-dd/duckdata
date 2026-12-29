// duckdata's fourth colours, kept as v1.1: the ramps of v1.2, with deeper colours on a warmer pink.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { DashboardPalette } from "./types";

// Any of the three suits ordered data. lapaz is the default: it has the widest range of lightness, and
// its light end is close to the figure background. The numbers are where each ramp's dark tail ends when 1 is its
// clearest colour; buda has no tail, as it is clearest at its end.
const sequentials = {
  acton: sequential(crameri.acton, 2.5),
  lapaz: sequential(crameri.lapaz, 1.5),
  buda: sequential(crameri.buda, 1),
};

export const duckdataV11: Omit<DashboardPalette, "dark"> = {
  figure_background: "#fbeeeb",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#55adf2", "#f5911c", "#c58fe8", "#e96664", "#6dbb69", "#f6f504", "#2cf4f2"],
  sequential: sequentials.lapaz,
  sequentials,
  diverging: diverging(crameri.cork, 2),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.vikO),
};
