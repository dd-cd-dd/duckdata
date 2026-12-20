// The dashboards' palette as they use it: its colours, and neutrals that follow the ground.
import { duckdata } from "./duckdata";
import type { CssColor, DivergingContinuous, Palette } from "./types";

/** The palette of every dashboard. */
export const palette: Palette = duckdata;

/**
 * Text and structure inks, as CSS variables that app.css mixes for each ground: black on the white
 * page and on a chart's ground (`.chart-ground`), white on a black plot field (`.on-black`), where
 * marks in one of the scientific ramps sit, and black on the white field (`.on-white`) of marks in
 * the diverging one. For the DOM and SVG only: a canvas cannot read them, but for `light`, which is
 * white on every ground.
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
  /** The ground itself. On a chart's ground it only goes behind text, as a knock-out. */
  surface: "var(--page)",
  /** Text on a dark fill, and the inside of a hollow mark. */
  light: "#ffffff",
} as const;

/**
 * Rises and falls, −10 to 10, for a white plot field: green above zero, blue below, and near white
 * at zero. Both ends are nearly black.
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
