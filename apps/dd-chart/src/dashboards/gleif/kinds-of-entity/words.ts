import { formatPercent } from "../format";
import { AS_OF, BINS, STEP, timeAt, timeOf } from "./load";

// Dates and spans of age in words. Dates are the calendar's, carried back before 1582 unchanged.

const day = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });
const shortMonth = new Intl.DateTimeFormat("en-GB", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
/** "17 September 2012", of "2012-09-17". */
export const formatDay = (iso: string): string => day.format(timeOf(iso));
/** "Dec 2026". */
export const formatMonthShort = (iso: string): string => shortMonth.format(timeOf(iso));
/** A share to one decimal, but never "0.0%" of what there is some of. */
export const formatShare = (n: number, of: number): string =>
  n > 0 && n / of < 0.0005 ? "under 0.1%" : formatPercent(n / of);
/** The year of a UTC time. */
const yearOf = (time: number): string => String(new Date(time).getUTCFullYear());

/** The span a bin of age covers, in years, or in months for the last seven years. */
export function foundedIn(bin: number): string {
  // The first date that is used, and the last.
  const from = bin === BINS - 1 ? timeOf("0300-01-01") : timeAt((bin + 1) * STEP);
  const to = bin === 0 ? timeOf(AS_OF) : timeAt(bin * STEP);
  const write = (time: number): string => (bin < 6 ? shortMonth.format(time) : yearOf(time));
  return `${write(from)} to ${write(to)}`;
}
