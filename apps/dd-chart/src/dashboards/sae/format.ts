// The sae dashboard's one set of number, date and list formatters. A minus is a true minus.

const exact = new Intl.NumberFormat("en", { maximumFractionDigits: 0 });
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 });
const twoFigures = new Intl.NumberFormat("en", { maximumSignificantDigits: 2 });
const minus = (text: string): string => text.replace("-", "−");

/** "1,234,500". */
export const formatCount = (n: number): string => minus(exact.format(n));
/** "+2,300", "−84,400". */
export const formatSignedCount = (n: number): string => `${n > 0 ? "+" : ""}${formatCount(n)}`;
/** "18M", "4.82M", "294K". */
export const formatCompact = (n: number): string => compact.format(n);
/** "46×", "1.9×", "0.065×". */
export const formatMultiple = (m: number): string => `${twoFigures.format(m)}×`;
/** A fraction as a percentage: 0.031 is "3.1%". */
export const formatPercent = (f: number, digits = 1): string => `${(f * 100).toFixed(digits)}%`;
/** A fraction as a change: "+2.1%", "−9.1%", and "0.0%" where it rounds to nothing. */
export function formatChange(f: number, digits = 1): string {
  const text = formatPercent(Math.abs(f), digits);
  return Number(text.slice(0, -1)) === 0 ? text : `${f > 0 ? "+" : "−"}${text}`;
}
/** "$31.02". */
export const formatDollars = (usd: number): string => `$${usd.toFixed(2)}`;
/** "38.2": average weekly hours. */
export const formatHours = (hours: number): string => hours.toFixed(1);
/** "0.63", "−0.01": a correlation. */
export const formatR = (r: number): string => minus(r.toFixed(2));
/** "1st", "2nd", "53rd", "11th". */
export function ordinal(n: number): string {
  const teen = n % 100 >= 11 && n % 100 <= 13;
  return `${String(n)}${teen ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th")}`;
}

export const MONTHS = [
  ...["January", "February", "March", "April", "May", "June", "July", "August"],
  ...["September", "October", "November", "December"],
] as const;
/** "Jul 2009", or with `long` "July 2009"; `month` is 1-12. */
export const formatMonth = (m: { readonly year: number; readonly month: number }, long = false) =>
  `${(MONTHS[m.month - 1] ?? "").slice(0, long ? undefined : 3)} ${String(m.year)}`;

/** "a", "a and b", "a, b and c". */
export const listing = (items: readonly string[]): string =>
  items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1) ?? ""}`;
