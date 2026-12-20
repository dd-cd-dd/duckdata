// The colours the dashboards use today, as they are: Plotly's, on white with near-black ink.
import { crameri } from "./crameri";
import { ink, plotly } from "./plotly";
import { cyclic, diverging, multiSequential, sequential } from "./ramp";
import type { Palette } from "./types";

const [first, second, third, fourth, fifth, sixth, seventh] = plotly.categorical;

export const draft: Palette = {
  chart_background: ink.surface,
  marker_color: ink.primary,
  font_color: ink.primary,
  categorical: [first, second, third, fourth, fifth, sixth, seventh],
  sequential: sequential(plotly.sequential),
  diverging: diverging(plotly.diverging),
  // The dashboards have no colours of their own for these four, so they are Crameri's.
  sequential_fallback: sequential(crameri.acton),
  diverging_fallback: diverging(crameri.tofino),
  multi_sequential: multiSequential(crameri.bukavu),
  cyclic: cyclic(crameri.corkO),
};
