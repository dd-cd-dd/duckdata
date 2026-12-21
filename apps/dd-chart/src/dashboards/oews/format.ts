// The dashboard's one set of number formatters, and the text measure its labels are placed by.

const exact = new Intl.NumberFormat("en");
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 });
const twoFigures = new Intl.NumberFormat("en", { maximumSignificantDigits: 2 });

/** "4,305,810". */
export const formatCount = (n: number): string => exact.format(n);

/** Jobs to three significant figures: "155M", "4.31M", "42.7K", "950". */
export const formatJobs = (n: number): string => compact.format(n);

/** Whole dollars: "$50,980". */
export const formatDollars = (n: number): string => `$${exact.format(Math.round(n))}`;

/** Whole thousands of dollars, for axes and prose, with the K of the compact counts: "$35K". */
export const formatK = (n: number): string => `$${String(Math.round(n / 1000))}K`;

/** A ratio as a signed change: 1.8 is "+80%", 0.91 is "−9%", 1 is "0%". */
export function formatChange(ratio: number): string {
  const pct = Math.round((ratio - 1) * 100);
  return pct === 0 ? "0%" : `${pct > 0 ? "+" : "−"}${String(Math.abs(pct))}%`;
}

/** A fraction as a percentage, whole from 10% and to two figures below: "52%", "4.2%", "0.06%". */
export function formatPercent(fraction: number): string {
  const pct = fraction * 100;
  return `${pct >= 9.5 ? String(Math.round(pct)) : twoFigures.format(pct)}%`;
}

/** A multiple: "2.3×" (or "1.23×" with two decimals), whole from 10: "31×", "123×". */
export const formatTimes = (r: number, decimals = 1): string =>
  `${r >= 9.95 ? String(Math.round(r)) : r.toFixed(decimals)}×`;

/** A BLS title in sentence case: "Retail Salespersons" is "Retail salespersons". */
export const sentenceCase = (title: string): string =>
  title.charAt(0) + title.slice(1).toLowerCase();

import { chartFont } from "../../font";

let canvas: CanvasRenderingContext2D | null | undefined;
const widths = new Map<string, number>();

/** The rendered width in px of `text` in the chart font at `size` px and `weight`, memoised. */
export function textWidth(text: string, size: number, weight = 400): number {
  const key = `${String(weight)} ${String(size)} ${text}`;
  const known = widths.get(key);
  if (known !== undefined) return known;
  canvas ??= document.createElement("canvas").getContext("2d");
  let width = text.length * size * 0.6;
  if (canvas) {
    canvas.font = `${String(weight)} ${String(size)}px ${chartFont()}`;
    width = canvas.measureText(text).width;
  }
  widths.set(key, width);
  return width;
}
