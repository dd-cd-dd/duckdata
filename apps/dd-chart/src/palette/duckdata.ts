// duckdata's own colours, v1.2: charts in black ink on pale pink figures, or in pale pink ink on grey
// ones where the system is dark, with Crameri's ramps. The ramps are made for the light figures alone.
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
  figure_background: "#fef2fa",
  marker_color: "#000000",
  font_color: "#000000",
  dark: { figure_background: "#766f74", marker_color: "#f7e4e4", font_color: "#f7e4e4" },
  categorical: ["#99adff", "#ffa524", "#ffb8ff", "#ff8387", "#40ed95", "#d2da06", "#70e0fe"],
  sequential: sequentials.lapaz,
  sequentials,
  diverging: diverging(crameri.cork, 2),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.vikO),
};
