// Static palettes shared by every dashboard. Add new ones beside these; reuse one where it fits.
import { draft } from "./draft";
import { duckdata } from "./duckdata";
import { duckdataV01 } from "./duckdata-v0.1";
import type { Palette } from "./types";

export { ink as plotlyInk, plotly, plotlyGeo } from "./plotly";
export { change, ink, labelInk, palette } from "./theme";
export type * from "./types";

export type PaletteName = "draft" | "v0.1" | "duckdata";

const palettes: Record<PaletteName, Palette> = { draft, "v0.1": duckdataV01, duckdata };

/** The default palette, or the one a chart names. */
export function getPalette(name: PaletteName = "duckdata"): Palette {
  return palettes[name];
}
