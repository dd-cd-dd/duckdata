// duckdata's own colours: black on yellow, with Crameri's ramps.
import { crameri } from "./crameri";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { Palette } from "./types";

export const duckdata: Palette = {
  page_background: "#fff76b",
  marker_color: "black",
  font_color: "black",
  // Chosen in HCL; each line's comment is the hue, chroma and luminance chroma.hcl() takes.
  categorical: [
    "#83d5ab", // 159.248, 36.654, 79.243
    "#d2542e", // 44.103, 66.527, 52.112
    "#785dd4", // 304.21, 69.985, 47.719
    "#ea696c", // 24.732, 55.229, 60.501
    "#963e7f", // 337.078, 48.795, 40.35
    "#a792f3", // 302.094, 54.261, 65.938
    "#6d615d", // 44.848, 5.711, 42.141
  ],
  sequential: sequential(crameri.oslo),
  sequential_fallback: sequential(crameri.acton),
  diverging: diverging(crameri.berlin),
  diverging_fallback: diverging(crameri.tofino),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
