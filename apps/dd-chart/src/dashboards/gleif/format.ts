import { TEXT, chartFont } from "../../font";

// The dashboard's one set of formatters. Fractions in, true minus signs out.

const whole = new Intl.NumberFormat("en-GB");

/** "3,544,228". */
export const formatCount = (n: number): string => whole.format(n);
/** A count for an axis or a label: "3.5m", "424k", "9.7k", "950". */
export function formatCompact(n: number): string {
  const abs = Math.abs(n);
  // The unit is chosen after rounding, so 999,960 is "1m" and not "1000k".
  const [scaled, unit] =
    abs >= 999_500 ? [abs / 1e6, "m"] : abs >= 999.5 ? [abs / 1e3, "k"] : [abs, ""];
  const text = unit === "" || scaled >= 99.95 ? scaled.toFixed(0) : scaled.toFixed(1);
  return `${n < 0 ? "−" : ""}${text.replace(/\.0$/, "")}${unit}`;
}
/** A fraction as a percentage: "46.9%", "−0.4%" with a true minus sign, "34%" with no digits; never "−0.0%". */
export const formatPercent = (fraction: number, digits = 1): string =>
  `${(fraction * 100)
    .toFixed(digits)
    .replace(/^-(0\.?0*)$/, "$1")
    .replace(/^-/, "−")}%`;
/** A fraction as a whole percentage, for a mark: "34%", "−27%", "+47%" where `signed`; never "−0%". */
export const formatPercentWhole = (fraction: number, signed = false): string =>
  `${signed && Math.round(fraction * 100) > 0 ? "+" : ""}${formatPercent(fraction, 0)}`;
/** A change: "+613", "−429" with a true minus sign, "+1.5" with digits, "0" for what rounds to zero. */
export function formatSigned(v: number, digits = 0): string {
  const text = Math.abs(v).toLocaleString("en-GB", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return /[1-9]/.test(text) ? `${v < 0 ? "−" : "+"}${text}` : "0";
}

/** "1 group", "247 groups"; a plural that is not the singular with an s is given: `plural(2, "entry", "entries")`. */
export const plural = (n: number, one: string, many = `${one}s`): string =>
  `${formatCount(n)} ${n === 1 ? one : many}`;

const context = document.createElement("canvas").getContext("2d");

/** The width in px of `text` as a mark label in the chart font. */
export function textWidth(text: string): number {
  if (context === null) return text.length * 6.5;
  context.font = `${String(TEXT.markLabel)}px ${chartFont()}`;
  return context.measureText(text).width;
}
