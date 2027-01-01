import { chartFont } from "../../font";

const context = document.createElement("canvas").getContext("2d");

/** The rendered width in px of `text` at a font weight and size (px) in the chart font. */
export function textWidth(text: string, weight: number, size: number): number {
  if (context === null) return text.length * size * 0.6;
  context.font = `${String(weight)} ${String(size)}px ${chartFont()}`;
  return context.measureText(text).width;
}
