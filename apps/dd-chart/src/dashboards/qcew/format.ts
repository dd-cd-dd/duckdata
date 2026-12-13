// The dashboard's one set of formatters. Fractions in, true minus signs out.

export const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

/** A month counted from January of year 0 (year × 12 + month − 1): "Apr 2020". */
export const formatMonth = (month: number): string =>
  `${MONTHS[month % 12]?.slice(0, 3) ?? ""} ${String(Math.floor(month / 12))}`;

/** A quarter counted from Q1 of year 0 (year × 4 + quarter − 1): "2026 Q2". */
export const formatQuarter = (quarter: number): string =>
  `${String(Math.floor(quarter / 4))} Q${String((quarter % 4) + 1)}`;

const minus = (v: number, text: string): string => `${v < 0 ? "−" : ""}${text}`;
const exact = new Intl.NumberFormat("en");
const compact = new Intl.NumberFormat("en", {
  notation: "compact",
  minimumSignificantDigits: 3,
  maximumSignificantDigits: 3,
});
const compactShort = new Intl.NumberFormat("en", {
  notation: "compact",
  maximumSignificantDigits: 3,
});

/** An exact count: "1,023,319". */
export const formatCount = (n: number): string => minus(n, exact.format(Math.abs(Math.round(n))));

/** A count to three figures past a thousand: "135M", "2.75M", "410", "−19.8M". */
export const formatCompact = (n: number): string =>
  Math.abs(n) < 1000 ? formatCount(n) : minus(n, compact.format(Math.abs(n)));

/** A round count for a tick or a key: "100K", "1M", "2.5M". */
export const formatCompactShort = (n: number): string => compactShort.format(n);

/** Dollars, whole by default: "$27,798", "$0.76" with two digits. */
export const formatDollars = (v: number, digits = 0): string =>
  minus(
    v,
    `$${Math.abs(v).toLocaleString("en", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`,
  );

/** Round dollars for a tick or a threshold: "$25K", "$150K". */
export const formatDollarsShort = (v: number): string => `$${compactShort.format(v)}`;

/** A fraction as a percentage: "28%", "12.9%". */
export const formatPercent = (fraction: number, digits = 0): string =>
  `${minus(fraction, Math.abs(fraction * 100).toFixed(digits))}%`;

/** A fractional change, signed: "+3.4%", "−15.8%", "0.0%". */
export function formatChange(fraction: number, digits = 1): string {
  const text = Math.abs(fraction * 100).toFixed(digits);
  return `${Number(text) === 0 ? "" : fraction < 0 ? "−" : "+"}${text}%`;
}

/** `part` as a share of `whole`: "41%", "28.2%"; never 100% unless it is all of it. */
export function formatShare(part: number, whole: number, digits = 0): string {
  const share = whole > 0 ? (part / whole) * 100 : 0;
  return `${(part < whole ? Math.min(share, 100 - 10 ** -digits) : share).toFixed(digits)}%`;
}

/** A ratio: "1.73×", "4.3×" with one digit. */
export const formatRatio = (r: number, digits = 2): string => `${r.toFixed(digits)}×`;

/** "a", "a and b", "a, b and c". */
export function formatList(items: readonly string[]): string {
  return items.length <= 1
    ? (items[0] ?? "")
    : `${items.slice(0, -1).join(", ")} and ${items.at(-1) ?? ""}`;
}

/** A span of years: "2008–10", "1999–2001", "2020". */
export const formatYears = (from: number, to: number): string =>
  from === to
    ? String(from)
    : `${String(from)}–${String(to).slice(Math.floor(from / 100) === Math.floor(to / 100) ? 2 : 0)}`;
