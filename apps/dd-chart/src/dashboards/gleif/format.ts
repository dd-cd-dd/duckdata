import { TEXT, chartFont } from "../../font";

// The dashboard's one set of formatters, for counts and shares: none of them is ever below zero.

const whole = new Intl.NumberFormat("en-GB");

/** "3,544,228". */
export const formatCount = (n: number): string => whole.format(n);
/** A count for an axis or a label: "3.5m", "424k", "9.7k", "950". */
export function formatCompact(n: number): string {
  // The unit is chosen after rounding, so 999,960 is "1m" and not "1000k".
  const [scaled, unit] = n >= 999_500 ? [n / 1e6, "m"] : n >= 999.5 ? [n / 1e3, "k"] : [n, ""];
  return `${scaled.toFixed(unit === "" || scaled >= 99.95 ? 0 : 1).replace(/\.0$/, "")}${unit}`;
}
/** A fraction as a percentage: "46.9%", or "47%" with no digits. */
export const formatPercent = (fraction: number, digits = 1): string =>
  `${(fraction * 100).toFixed(digits)}%`;
export const formatPercentWhole = (fraction: number): string => formatPercent(fraction, 0);

const long = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });
/** "30 December 2026", of "2026-12-30" or of an instant, whose day is then UTC's. */
export const formatDay = (iso: string): string => long.format(new Date(iso));

const conjunction = new Intl.ListFormat("en-GB", { type: "conjunction" });
/** "a", "a and b", "a, b and c". */
export const listed = (parts: readonly string[]): string => conjunction.format(parts);

/** "1 group", "247 groups"; a plural that is not the singular with an s is given: `plural(2, "entry", "entries")`. */
export const plural = (n: number, one: string, many = `${one}s`): string =>
  `${formatCount(n)} ${n === 1 ? one : many}`;

/** A row of a tooltip under its heading. */
export interface TipRow {
  /** What the value is; alone, a sentence across the box. */
  readonly label: string;
  /** The value, right-aligned in tabular figures. */
  readonly value?: string;
  /** A swatch before the label, in the colour of the mark the row is about. */
  readonly colour?: string;
}
/** A tooltip in one line, for a screen reader. */
export const spoken = (title: string, rows: readonly TipRow[]): string =>
  `${title}: ${rows.map((r) => `${r.label} ${r.value ?? ""}`.trim()).join(", ")}`;

const context = document.createElement("canvas").getContext("2d");

/** The width in px of `text` as a mark label in the chart font. */
export function textWidth(text: string): number {
  if (context === null) return text.length * 6.5;
  context.font = `${String(TEXT.markLabel)}px ${chartFont()}`;
  return context.measureText(text).width;
}
