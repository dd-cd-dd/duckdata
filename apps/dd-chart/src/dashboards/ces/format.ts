import { change } from "../../palette";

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

/** A month counted from January of year 0 (year × 12 + month − 1): "Dec 2007". */
export const formatMonth = (month: number): string =>
  `${MONTHS[month % 12]?.slice(0, 3) ?? ""} ${String(Math.floor(month / 12))}`;

const sign = (v: number, text: string): string =>
  `${v > 0 && Number(text) !== 0 ? "+" : v < 0 && Number(text) !== 0 ? "−" : ""}${text}`;

const compact = new Intl.NumberFormat("en", {
  notation: "compact",
  minimumSignificantDigits: 3,
  maximumSignificantDigits: 3,
});

/** Jobs to three significant figures past a thousand: "27.3M", "906K", "412". */
export const formatJobs = (n: number): string =>
  Math.abs(n) < 1000 ? String(Math.round(n)) : compact.format(n);

/** A change in jobs, signed: "+212K", "−19.6M". */
export const formatJobsChange = (n: number): string =>
  `${n > 0 ? "+" : n < 0 ? "−" : ""}${formatJobs(Math.abs(n))}`;

/** A fraction as a percentage: "30.8%". */
export const formatPercent = (fraction: number, digits = 1): string =>
  `${(fraction * 100).toFixed(digits)}%`;

/** A fractional change, signed: "+3.4%", "−6.3%", "0.0%". */
export const formatChange = (fraction: number, digits = 1): string =>
  `${sign(fraction, Math.abs(fraction * 100).toFixed(digits))}%`;

/** A difference of two fractions in percentage points: "23.4 points", "+2.8 points" when signed. */
export const formatPoints = (fraction: number, signed = false): string => {
  const text = Math.abs(fraction * 100).toFixed(1);
  return `${signed ? sign(fraction, text) : (fraction * 100).toFixed(1)} points`;
};

const cents = new Intl.NumberFormat("en", { style: "currency", currency: "USD" });
const dollars = new Intl.NumberFormat("en", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

/** "$20.88", or "$2,625" without cents. */
export const formatDollars = (v: number, withCents = true): string =>
  (withCents ? cents : dollars).format(v);

/** "36.9 hours". */
export const formatHours = (h: number): string => `${h.toFixed(1)} hours`;

/** "a", "a and b", "a, b and c"; `sep` between all but the last pair. */
export function formatList(items: readonly string[], sep = ", "): string {
  return items.length <= 1
    ? (items[0] ?? "")
    : `${items.slice(0, -1).join(sep)} and ${items.at(-1) ?? ""}`;
}

/** A span of years: "2007–14", "1999–2001", "2020". */
export const formatYears = (from: number, to: number): string =>
  from === to
    ? String(from)
    : `${String(from)}–${String(to).slice(Math.floor(from / 100) === Math.floor(to / 100) ? 2 : 0)}`;

/** Years with runs as spans: "1991, 2001–03 and 2008–10". */
export function formatYearRuns(years: readonly number[]): string {
  const runs: [number, number][] = [];
  for (const y of years) {
    const run = runs.at(-1);
    if (run?.[1] === y - 1) run[1] = y;
    else runs.push([y, y]);
  }
  return formatList(runs.map(([a, b]) => formatYears(a, b)));
}

/** A heatmap's diverging scale, in fractions: its clearest colours are at ±`clearest`, an ordinary
 * large value; it runs on into its dark ends as far as ±`clamp`, and holds there. */
export interface HeatScale {
  readonly clearest: number;
  readonly clamp: number;
}
/** Yearly changes in jobs: a severe year stands out from a bad one, though 2020's run to tens of percent. */
export const GROWTH: HeatScale = { clearest: 0.08, clamp: 0.12 };
/** Seasonal gaps: most are within 2%, and about one in twenty is past 5%. */
export const SEASON: HeatScale = { clearest: 0.05, clamp: 0.08 };
/** A fraction as a fill: blue below zero and green above, for a white plot field. */
export const diverging = (value: number, { clearest, clamp }: HeatScale): string =>
  change(Math.max(-clamp, Math.min(clamp, value)) / clearest);
