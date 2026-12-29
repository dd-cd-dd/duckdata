// Static palettes shared by every dashboard. Add new ones beside these; reuse one where it fits.
import { draft } from "./draft";
import { duckdata } from "./duckdata";
import { duckdataV01 } from "./duckdata-v0.1";
import { duckdataV02 } from "./duckdata-v0.2";
import { duckdataV10 } from "./duckdata-v1.0";
import { duckdataV11 } from "./duckdata-v1.1";
import type { Palette } from "./types";

export { ink as plotlyInk, plotly, plotlyGeo } from "./plotly";
export { change, ink, labelInk, palette } from "./theme";
export type * from "./types";

export type PaletteName = "draft" | "v0.1" | "v0.2" | "v1.0" | "v1.1" | "v1.2";

const palettes: Record<PaletteName, Palette> = {
  draft,
  "v0.1": duckdataV01,
  "v0.2": duckdataV02,
  "v1.0": duckdataV10,
  "v1.1": duckdataV11,
  "v1.2": duckdata,
};

/** The default palette, or the one a chart names. */
export function getPalette(name: PaletteName = "v1.2"): Palette {
  return palettes[name];
}
