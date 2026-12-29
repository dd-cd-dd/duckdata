// The dashboards' palette as they use it: its colours, and neutrals that follow the background.
import { duckdata } from "./duckdata";
import type { CssColor, DashboardPalette, DivergingContinuous } from "./types";

/** The palette of every dashboard. */
export const palette: DashboardPalette = duckdata;

/**
 * Text and structure inks, as CSS variables that app.css mixes for each background: the page's own,
 * the palette's in a figure, and white (`.on-white`) in tooltips and the field behind marks in the
 * diverging ramp. For the DOM and SVG only: a canvas cannot read them, but for
 * `light`, which is white on all three.
 */
export const ink = {
  primary: "var(--ink)",
  tinted: "var(--ink-tinted)",
  secondary: "var(--ink-secondary)",
  mixed: "var(--ink-mixed)",
  axis: "var(--ink-axis)",
  hairline: "var(--ink-hairline)",
  track: "var(--ink-track)",
  wash: "var(--ink-wash)",
  /** The background itself. In a figure it goes behind text, as a knock-out, and in the gaps that part
   * marks. */
  surface: "var(--surface)",
  /** The inside of a hollow mark: white, or the background itself where that is dark. */
  hollow: "var(--hollow)",
  /** Text on a dark fill. */
  light: "#ffffff",
} as const;

/**
 * Rises and falls, for a white plot field: green above zero, blue below, and near white at zero. They
 * are clearest at ±1; on from there both darken, and are nearly black at ±2.
 */
export const change: DivergingContinuous = (d) => palette.diverging.continuous(d);

/** Text ink on a "#rrggbb" fill: black or white, whichever has the higher contrast. */
export function labelInk(fill: CssColor): CssColor {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((i) => {
    const c = Number.parseInt(fill.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  const on = 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
  return on / 0.05 >= 1.05 / on ? palette.marker_color : ink.light;
}
