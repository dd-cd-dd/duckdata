import type { Float64, Int32 } from "apache-arrow";
import { fetched } from "../../../access";
import { formatPercent } from "../format";

/**
 * Where a rate sits on the price grid: on an eighth of a point (6.625), one hundredth or one
 * thousandth under a half or whole point (5.99, 6.49, 6.999), or anywhere else.
 */
export type Kind = "eighth" | "under" | "other";

export const kindOf = (milli: number): Kind =>
  milli % 125 === 0 ? "eighth" : milli % 500 === 490 || milli % 500 === 499 ? "under" : "other";

export const KIND_LABEL: Readonly<Record<Kind, string>> = {
  eighth: "on an eighth of a point",
  under: "just under a half or whole point",
  other: "off the grid",
};

/** The drawn rate axis, in thousandths of a point; 98.4% to 99.97% of each year's rates fall inside. */
export const LOW = 1500;
export const HIGH = 11000;

/** How many 30-year loans of one year carry one exact rate. */
export interface Count {
  /** The note rate in thousandths of a point: 6625 is 6.625%. Every filed rate has at most three decimals. */
  readonly milli: number;
  readonly loans: number;
}

/** One year's 30-year rates: every distinct rate with its count, and what they add up to. */
export interface Spread {
  readonly year: number;
  /** Ascending by rate. */
  readonly counts: readonly Count[];
  readonly loans: number;
  readonly q1: number;
  readonly median: number;
  readonly q3: number;
  /** The single most common rate. */
  readonly mode: Count;
  readonly shares: Readonly<Record<Kind, number>>;
  /** Share of the year's loans whose rate is off the drawn axis, below LOW or above HIGH. */
  readonly outside: number;
}

/**
 * Every distinct interest rate on one year's 30-year loans, with its count, and what they add up
 * to. A 30-year loan is a 360-month term with a reported rate spread, which excludes purchased
 * loans (so no loan is counted twice), reverse mortgages and the exempt; rates outside 0.5 to 20,
 * the FIG's own warning levels, are typos and typed codes (1111, 795,000) and are dropped. Three
 * columns of one year, about 20 MiB, return some 4,000 to 7,000 rows.
 */
export async function loadSpread(year: number): Promise<Spread> {
  const counts = await fetched<{ milli: Int32; loans: Float64 }>(
    `select round(interest_rate * 1000)::int as milli, count(*)::double as loans
from lake.data.ffiec.hmda.repayment_terms
where activity_year = ${String(year)} and loan_term_months = 360 and rate_spread_status = 'reported'
  and interest_rate between 0.5 and 20
group by 1
order by 1`,
    { by: "activity_year", values: [year] },
  );
  const loans = counts.reduce((sum, c) => sum + c.loans, 0);
  const [head] = counts;
  if (head === undefined) throw new Error(`no 30-year loans with a rate in ${String(year)}`);
  // The rate at which the running count first reaches each share of the year's loans.
  const at = (p: number): number => {
    let running = 0;
    for (const c of counts) if ((running += c.loans) >= p * loans) return c.milli;
    return counts.at(-1)?.milli ?? head.milli;
  };
  const by: Record<Kind, number> = { eighth: 0, under: 0, other: 0 };
  let mode = head;
  let outside = 0;
  for (const c of counts) {
    by[kindOf(c.milli)] += c.loans;
    if (c.loans > mode.loans) mode = c;
    if (c.milli < LOW || c.milli > HIGH) outside += c.loans;
  }
  return {
    year,
    counts,
    loans,
    q1: at(0.25),
    median: at(0.5),
    q3: at(0.75),
    mode,
    shares: { eighth: by.eighth / loans, under: by.under / loans, other: by.other / loans },
    outside: outside / loans,
  };
}

/** A rate in thousandths of a point as a percent with no trailing zeros: 6.625%, 6.5%, 5.99%, 7%. */
export const formatRate = (milli: number): string =>
  `${(milli / 1000).toFixed(3).replace(/\.?0+$/, "")}%`;

/** A span of rates in points: "0.5 point", "1.875 points". */
export const formatPoints = (milli: number): string =>
  `${(milli / 1000).toFixed(3).replace(/\.?0+$/, "")} ${milli === 1000 ? "point" : "points"}`;

/** A share of a year's loans: one decimal, three for the slivers under a tenth of a percent. */
export const formatShare = (share: number): string => formatPercent(share, share < 0.001 ? 3 : 1);
