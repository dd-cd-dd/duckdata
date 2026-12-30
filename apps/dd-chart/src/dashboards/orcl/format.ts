import { TEXT, chartFont } from "../../font";

// The dashboard's one set of formatters. Fractions in, true minus signs out. A day is whole days
// since 1970-01-01, a quarter is year × 4 + quarter − 1 and a financial year is the calendar year
// it ends in (see data.ts).

export const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

const whole = new Intl.NumberFormat("en-GB");

/** "31,275". */
export const formatCount = (n: number): string => whole.format(n);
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

/** Pounds in full: "£7,500", "£264,340", "£12.50" where there are pence, "−£300". */
export function formatGbp(pounds: number): string {
  const abs = Math.abs(pounds);
  const pence = !Number.isInteger(abs);
  const text = abs.toLocaleString("en-GB", {
    minimumFractionDigits: pence ? 2 : 0,
    maximumFractionDigits: pence ? 2 : 0,
  });
  return `${pounds < 0 ? "−" : ""}£${text}`;
}
/** Pounds for an axis or a label: "£1.2m", "£264k", "£10k", "£2.5k", "£950", "−£1.2m". */
export function formatGbpCompact(pounds: number): string {
  const abs = Math.abs(pounds);
  // The unit is chosen after rounding, so 999,960 is "£1m" and not "£1000k".
  const [scaled, unit] =
    abs >= 999_500 ? [abs / 1e6, "m"] : abs >= 999.5 ? [abs / 1e3, "k"] : [abs, ""];
  const text = unit === "" || scaled >= 99.95 ? scaled.toFixed(0) : scaled.toFixed(1);
  return `${pounds < 0 ? "−" : ""}£${text.replace(/\.0$/, "")}${unit}`;
}

/**
 * Pounds in thousands to one decimal, for labels too narrow for the pounds in full, under a title
 * that says "£ thousand": "10.7", "0.9", and "0" for none.
 */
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

/**
 * A financial year, April to March, by the calendar year it ends in: 2015 is "2014-15", as the
 * Registrar's statements and `accounts_years.financial_year` write it.
 */
export const formatFinancialYear = (endYear: number): string =>
  `${String(endYear - 1)}-${String(endYear % 100).padStart(2, "0")}`;
/** The same for a crowded axis: 2015 is "14-15". */
export const formatFinancialYearShort = (endYear: number): string =>
  formatFinancialYear(endYear).slice(2);

const DAY = 86_400_000;
/** A day (whole days since 1970-01-01): "13 Feb 2025". */
export function formatDay(day: number): string {
  const d = new Date(day * DAY);
  return `${String(d.getUTCDate())} ${MONTHS[d.getUTCMonth()] ?? ""} ${String(d.getUTCFullYear())}`;
}

/** How a tooltip or a table's caption marks a fact typed in by hand (a `TypedIn` of data.ts): "typed in, 30 Dec 2026". */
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
/**
 * The one short name of a firm, for every label, key and tooltip heading: its name on the register
 * less a closing Limited, Ltd, LLP, (UK) or Holdings, however many it ends in, or the name the
 * table above gives it. "Lansons Communications Holdings Limited" is "Lansons Communications".
 */
export function firmShort(name: string): string {
  const lower = name.trim().toLowerCase();
  const known = SHORT_NAMES.find(([begins]) => lower.startsWith(begins));
  if (known !== undefined) return known[1];
  let short = name.trim();
  for (;;) {
    const less = short.replace(/[\s,]+(?:limited|ltd|llp|\(uk\)|holdings)\.?$/i, "");
    if (less === short) return short;
    short = less;
  }
}

/** "1 firm", "247 firms"; a plural that is not the singular with an s is given: `plural(2, "entry", "entries")`. */
export const plural = (n: number, one: string, many = `${one}s`): string =>
  `${formatCount(n)} ${n === 1 ? one : many}`;

const context = document.createElement("canvas").getContext("2d");

/** The width in px of `text` as a mark label in the chart font. */
export function textWidth(text: string): number {
  if (context === null) return text.length * 6.5;
  context.font = `${String(TEXT.markLabel)}px ${chartFont()}`;
  return context.measureText(text).width;
}
