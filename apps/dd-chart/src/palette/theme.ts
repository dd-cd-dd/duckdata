// The dashboards' palette as they use it: its colours, and neutrals that follow the ground.
import { duckdata } from "./duckdata";
import type { CssColor, DivergingContinuous, Palette } from "./types";

/** The palette of every dashboard. */
export const palette: Palette = duckdata;

/**
 * Text and structure inks, as CSS variables that app.css mixes from the ground's two colours: black
 * on the page's yellow, and the page's yellow inside `.on-black`, where every chart drawn in one of
 * the scientific ramps sits. For the DOM and SVG only: a canvas cannot read them.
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
  surface: "var(--page)",
} as const;

/**
 * Rises and falls, −10 to 10, for a chart on black: blue above zero, red below, and near black at
 * zero. The palette's ramp runs the other way, from blue up to red, which reads as a gain in red.
 */
export const change: DivergingContinuous = (d) => palette.diverging.continuous(-d);

/** Text ink on a "#rrggbb" fill: black or the page's yellow, whichever has the higher contrast. */
export function labelInk(fill: CssColor): CssColor {
  const luminance = (color: CssColor): number => {
    const [r = 0, g = 0, b = 0] = [1, 3, 5].map((i) => {
      const c = Number.parseInt(color.slice(i, i + 2), 16) / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const on = luminance(fill) + 0.05;
  return on / 0.05 >= (luminance(palette.page_background) + 0.05) / on
    ? palette.marker_color
    : palette.page_background;
}
