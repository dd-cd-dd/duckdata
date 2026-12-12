// The hmda dashboard's one set of number formatters. A minus is a true minus.

const exact = new Intl.NumberFormat("en", { maximumFractionDigits: 0 });
const compact = new Intl.NumberFormat("en", {
  notation: "compact",
  minimumSignificantDigits: 3,
  maximumSignificantDigits: 3,
});
const short = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 });
const tick = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 2 });

/** "663,472". */
export const formatCount = (n: number): string => exact.format(n);

/** Three significant figures past a thousand, exact below: "6.63M", "435K", "219". */
export const formatCompact = (n: number): string =>
  Math.abs(n) < 1000 ? exact.format(n) : compact.format(n);

/** An axis tick: "0", "5M", "200K". */
export const formatTick = (n: number): string => tick.format(n);

/**
 * A fraction as a percentage to `digits` decimals: 0.4615 is "46%". A sliver that would round to
 * nothing is "<1%" ("<0.1%" to one decimal), and nearly all that would round to everything ">99%".
 */
export function formatPercent(f: number, digits = 0): string {
  const [pct, step] = [f * 100, 10 ** -digits];
  if (pct > 0 && pct < step / 2) return `<${step.toFixed(digits)}%`;
  if (pct < 100 && pct >= 100 - step / 2) return `>${(100 - step).toFixed(digits)}%`;
  return `${pct.toFixed(digits)}%`;
}

/** A fraction as a signed whole-percent change: "+14%", "−32%", "0%". */
export function formatChange(c: number): string {
  const p = Math.round(c * 100);
  return p === 0 ? "0%" : `${p > 0 ? "+" : "−"}${String(Math.abs(p))}%`;
}

/** "$5,303". */
export const formatDollars = (n: number): string => `$${exact.format(n)}`;

/** A loan or home value, to three figures: "$380k", "$1.2M". */
export const formatAmount = (n: number): string => `$${short.format(n).replace("K", "k")}`;

/** A ratio of two rates: "2.8×". */
export const formatTimes = (r: number): string => `${r.toFixed(1)}×`;

/** "1st", "2nd", "34th", "101st". */
export function ordinal(n: number): string {
  const teen = n % 100 >= 11 && n % 100 <= 13;
  return `${formatCount(n)}${teen ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th")}`;
}
