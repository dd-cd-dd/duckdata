// duckdata's own colours, v1.1: charts in black ink on pale pink figures, with Crameri's ramps.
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

export const duckdata: DashboardPalette = {
  figure_background: "#fbeeeb",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#55adf2", "#f6f504", "#6dbb69", "#f5911c", "#2cf4f2", "#e96664", "#c58fe8"],
  sequential: sequentials.lapaz,
  sequentials,
  diverging: diverging(crameri.cork, 2),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.vikO),
};
