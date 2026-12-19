// Text measured on a canvas in the chart font, memoised; without a 2D context, 0.6 em a glyph.

import { chartFont } from "../../font";

let measurer: CanvasRenderingContext2D | null | undefined;
const widths = new Map<string, number>();

/** The rendered width in px of `text` at a font weight and size (px) in the chart font. */
export function textWidth(text: string, weight: number, size: number): number {
  const key = `${String(weight)} ${String(size)} ${text}`;
  const known = widths.get(key);
  if (known !== undefined) return known;
  measurer ??= document.createElement("canvas").getContext("2d");
  let width = text.length * size * 0.6;
  if (measurer) {
    measurer.font = `${String(weight)} ${String(size)}px ${chartFont()}`;
    width = measurer.measureText(text).width;
  }
  widths.set(key, width);
  return width;
}

/** `text` cut to fit `maxWidth` with a trailing "…", or "" if not even three letters fit. */
export function ellipsize(text: string, maxWidth: number, weight: number, size: number): string {
  if (textWidth(text, weight, size) <= maxWidth) return text;
  for (let n = text.length - 1; n >= 3; n--) {
    const cut = `${text.slice(0, n)}…`;
    if (textWidth(cut, weight, size) <= maxWidth) return cut;
  }
  return "";
}
