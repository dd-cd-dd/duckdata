// duckdata's own colours: charts in black ink on a pale pink ground, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { Palette } from "./types";

export const duckdata: Palette = {
  chart_background: "#fff6f3",
  marker_color: "#000000",
  font_color: "#000000",
  categorical: ["#00b0ff", "#ffdf00", "#81de4a", "#ff5900", "#05e9dc", "#ff4c87", "#d59fff"],
  sequential: sequential(crameri.oslo),
  sequential_fallback: sequential(crameri.acton),
  diverging: diverging(crameri.cork),
  diverging_fallback: diverging(crameri.tofino),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
