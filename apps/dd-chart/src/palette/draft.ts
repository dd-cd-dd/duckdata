// The colours the dashboards first used, kept as they were: Plotly's, on white with near-black ink.
import { crameri } from "./crameri";
import { ink, plotly } from "./plotly";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { PaletteWithFallbacks } from "./types";

const [first, second, third, fourth, fifth, sixth, seventh] = plotly.categorical;

export const draft: PaletteWithFallbacks = {
  figure_background: ink.surface,
  marker_color: ink.primary,
  font_color: ink.primary,
  categorical: [first, second, third, fourth, fifth, sixth, seventh],
  sequential: sequential(plotly.sequential, 1),
  diverging: diverging(plotly.diverging, 1.25),
  // The dashboards had no colours of their own for these four, so they are Crameri's.
  sequential_fallback: sequential(crameri.acton, 2.5),
  diverging_fallback: diverging(crameri.tofino, 1.25),
  multi_sequential: multiSequential(crameri.bukavu, 2),
  cyclic: cyclic(crameri.corkO),
};
