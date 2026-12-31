import { TEXT, chartFont } from "../../font";

// The dashboard's one set of formatters. Fractions in, true minus signs out. A day is whole days
// since 1970-01-01, a quarter is year × 4 + quarter − 1 and a financial year is the calendar year
// it ends in (see data.ts).

const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

/** "31,275". */
export const formatCount = (n: number): string => n.toLocaleString("en-GB");
const percent = (fraction: number, digits: number, signDisplay: "negative" | "exceptZero") =>
  fraction
    .toLocaleString("en-GB", {
      style: "percent",
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
      signDisplay,
    })
    .replace("-", "−");
/** A fraction as a percentage: "46.9%", "−0.4%", "34%" with no digits. */
export const formatPercent = (fraction: number, digits = 1): string =>
  percent(fraction, digits, "negative");
/** A fraction as a whole percentage, for a mark: "34%", "−27%", "+47%" where `signed`. */
export const formatPercentWhole = (fraction: number, signed = false): string =>
  percent(fraction, 0, signed ? "exceptZero" : "negative");
/** A change: "+613", "−429", "+1.5" with digits. */
export const formatSigned = (v: number, digits = 0): string =>
  v
    .toLocaleString("en-GB", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
      signDisplay: "exceptZero",
    })
    .replace("-", "−");

/** Pounds in full: "£7,500", "£12.50" where there are pence. */
export const formatGbp = (pounds: number): string =>
  pounds.toLocaleString("en-GB", {
    style: "currency",
    currency: "GBP",
    trailingZeroDisplay: "stripIfInteger",
  });
/** Pounds in thousands, for narrow labels under a title that says so: "10.7", and "0" for none. */
export const formatGbpThousands = (pounds: number): string =>
  pounds === 0 ? "0" : (pounds / 1e3).toFixed(1);

/** A quarter (year × 4 + quarter − 1): "2024 Q3". */
export const formatQuarter = (quarter: number): string =>
  `${String(Math.floor(quarter / 4))} Q${String((quarter % 4) + 1)}`;
/** A quarter by its months: "Jul to Sep 2024". */
export const formatQuarterMonths = (quarter: number): string =>
  `${MONTHS[(quarter % 4) * 3] ?? ""} to ${MONTHS[(quarter % 4) * 3 + 2] ?? ""} ${String(Math.floor(quarter / 4))}`;
/** A span of quarters: "2015 Q2 to 2016 Q4", or the one quarter if they are the same. */
export const formatQuarters = (from: number, to: number): string =>
  from === to ? formatQuarter(from) : `${formatQuarter(from)} to ${formatQuarter(to)}`;

/** A financial year, April to March, by the calendar year it ends in: 2015 is "2014-15". */
export const formatFinancialYear = (endYear: number): string =>
  `${String(endYear - 1)}-${String(endYear % 100).padStart(2, "0")}`;
/** The same for a crowded axis: 2015 is "14-15". */
export const formatFinancialYearShort = (endYear: number): string =>
  formatFinancialYear(endYear).slice(2);

/** A day (whole days since 1970-01-01): "13 Feb 2025". */
export function formatDay(day: number): string {
  const d = new Date(day * 86_400_000);
  return `${String(d.getUTCDate())} ${MONTHS[d.getUTCMonth()] ?? ""} ${String(d.getUTCFullYear())}`;
}

/** How the page marks a fact typed in by hand (a `TypedIn` of data.ts): "typed in, 30 Dec 2026". */
export const typedIn = (fact: { readonly typedOn: number }): string =>
  `typed in, ${formatDay(fact.typedOn)}`;

/** The firms whose short name is no part of their own: how each name begins, and what it is called. */
const SHORT_NAMES: readonly (readonly [begins: string, short: string])[] = [
  ["political lobbying & media relations", "PLMR"],
  ["pricewaterhousecoopers", "PwC"],
  ["ernst & young", "EY"],
  ["cms cameron mckenna", "CMS"],
  ["college green group", "College Green"],
];
/** The one short name of a firm: its own less any closing Limited, Ltd, LLP, (UK) or Holdings, or the one above. */
export function firmShort(name: string): string {
  const lower = name.trim().toLowerCase();
  return (
    SHORT_NAMES.find(([begins]) => lower.startsWith(begins))?.[1] ??
    name.trim().replace(/(?:[\s,]+(?:limited|ltd|llp|\(uk\)|holdings)\.?)+$/i, "")
  );
}

/** "1 firm", "247 firms"; a plural that is not the singular with an s is given: `plural(2, "entry", "entries")`. */
export const plural = (n: number, one: string, many = `${one}s`): string =>
  `${formatCount(n)} ${n === 1 ? one : many}`;

const NUMBERS = "no one two three four five six seven eight nine ten".split(" ");
/** A small count in words, as a sentence wants it: "ten", "16". */
export const inWords = (n: number): string => NUMBERS[n] ?? formatCount(n);
export const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);
/** "a, b and c". */
export const listed = (parts: readonly string[]): string =>
  new Intl.ListFormat("en-GB").format(parts);

const context = document.createElement("canvas").getContext("2d");

/** The width in px of `text` as a mark label in the chart font. */
export function textWidth(text: string): number {
  if (context === null) return text.length * 6.5;
  context.font = `${String(TEXT.markLabel)}px ${chartFont()}`;
  return context.measureText(text).width;
}
