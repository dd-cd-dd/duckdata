import { formatSigned } from "../format";
import type { Month } from "./load";

/** A policy rate below this (percent) is "at zero": the Fed's floor target range was 0 to 0.25. */
export const ZERO_BOUND = 0.25;

/** What the months say about the mortgage rate's tie to policy, all computed from the rows. */
export interface Summary {
  readonly first: Month;
  readonly last: Month;
  readonly count: number;
  /** Pearson correlation of mortgage on funds over every month. */
  readonly r: number;
  /** Least-squares line: mortgage = intercept + slope × funds. */
  readonly intercept: number;
  readonly slope: number;
  /** Months where the mortgage rate was below the policy rate, in date order. */
  readonly inverted: readonly Month[];
  /** The inverted months by run of consecutive calendar years: 1973–74, 1979–81. */
  readonly invertedRuns: readonly Run[];
  /** Months with the policy rate under ZERO_BOUND, in date order. */
  readonly zero: readonly Month[];
  readonly zeroRuns: readonly Run[];
  /** The cheapest mortgage month among `zero` (undefined if policy never reached zero). */
  readonly zeroLow: Month | undefined;
}

/** Months that fall in consecutive calendar years, with the first and last year. */
interface Run {
  readonly years: readonly [number, number];
  readonly months: readonly Month[];
}

export const gap = (m: Month): number => m.mortgage - m.funds;
export const year = (month: number): number => Math.floor(month / 12);

/** "+3.15 points", "−4.18 points". */
export const formatGap = (v: number): string => `${formatSigned(v, 2)} points`;
/** "1973–74", "1979–81", "1990". */
export const formatYears = ({ years: [a, b] }: Run): string =>
  a === b
    ? String(a)
    : `${String(a)}–${Math.floor(a / 100) === Math.floor(b / 100) ? String(b).slice(2) : String(b)}`;

/** "1973–74 and 1979–81"; "1990, 1995–96 and 2001". */
export function formatRuns(runs: readonly Run[]): string {
  const named = runs.map(formatYears);
  const end = named.pop();
  return end === undefined ? "" : named.length === 0 ? end : `${named.join(", ")} and ${end}`;
}

/** The summary of `months` (non-empty, in date order). */
export function summarise(months: readonly [Month, ...Month[]]): Summary {
  const n = months.length;
  const mx = months.reduce((s, m) => s + m.funds, 0) / n;
  const my = months.reduce((s, m) => s + m.mortgage, 0) / n;
  let [sxx, syy, sxy] = [0, 0, 0];
  for (const m of months) {
    sxx += (m.funds - mx) ** 2;
    syy += (m.mortgage - my) ** 2;
    sxy += (m.funds - mx) * (m.mortgage - my);
  }
  const slope = sxx === 0 ? 0 : sxy / sxx;
  const inverted = months.filter((m) => gap(m) < 0);
  // Runs of months whose calendar years follow on, in date order.
  const runs = (picked: readonly Month[]): Run[] =>
    picked.reduce<{ years: [number, number]; months: Month[] }[]>((all, m) => {
      const [y, run] = [year(m.month), all.at(-1)];
      if (run !== undefined && y - run.years[1] <= 1) {
        run.years[1] = y;
        run.months.push(m);
      } else all.push({ years: [y, y], months: [m] });
      return all;
    }, []);
  const zero = months.filter((m) => m.funds < ZERO_BOUND);
  const first = months[0];
  return {
    first,
    last: months.at(-1) ?? first,
    count: n,
    r: sxx === 0 || syy === 0 ? 0 : sxy / Math.sqrt(sxx * syy),
    intercept: my - slope * mx,
    slope,
    inverted,
    invertedRuns: runs(inverted),
    zero,
    zeroRuns: runs(zero),
    zeroLow: zero.reduce<Month | undefined>(
      (low, m) => (low === undefined || m.mortgage < low.mortgage ? m : low),
      undefined,
    ),
  };
}
