// Text measured on a canvas in the chart font, memoised; without a 2D context, 0.6 em a glyph.

import { chartFont } from "../../font";

let measurer: CanvasRenderingContext2D | null | undefined;
const widths = new Map<string, number>();

/** The rendered width in px of `text` at a size (px) and weight. */
export function textWidth(text: string, size: number, weight = 400): number {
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

/** `text` cut to fit `room` px with a trailing "…". */
export function fit(text: string, room: number, size: number, weight = 400): string {
  if (textWidth(text, size, weight) <= room) return text;
  let cut = text.length;
  while (cut > 1 && textWidth(`${text.slice(0, cut).trimEnd()}…`, size, weight) > room) cut--;
  return `${text.slice(0, cut).trimEnd()}…`;
}
