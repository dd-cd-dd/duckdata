import type { Float64, Int32 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";

/**
 * Where a rate sits on the price grid: on an eighth of a point (6.625), one hundredth or one
 * thousandth under a half or whole point (5.99, 6.49, 6.999), or anywhere else.
 */
export type Kind = "eighth" | "under" | "other";

export const kindOf = (milli: number): Kind =>
  milli % 125 === 0 ? "eighth" : milli % 500 === 490 || milli % 500 === 499 ? "under" : "other";

export const KIND: Readonly<
  Record<Kind, Readonly<Record<"label" | "example" | "colour", string>>>
> = {
  eighth: {
    label: "On an eighth of a point",
    example: "6.625%",
    colour: palette.categorical[0],
  },
  under: {
    label: "Just under a half or whole point",
    example: "6.49%, 5.99%",
    colour: palette.categorical[1],
  },
  other: { label: "Any other rate", example: "6.55%", colour: ink.axis },
};

/** The drawn rate axis, in thousandths of a point. */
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
  /** Shares of the year's loans: on an eighth, just under a half or whole point, off the drawn axis. */
  readonly eighth: number;
  readonly under: number;
  readonly outside: number;
}

/**
 * One year's rates on 360-month loans with a reported rate spread: originated, or approved and not
 * taken up. That leaves out purchased loans (so none is counted twice), reverse mortgages and the
 * exempt. Rates outside 0.5 to 20, the FIG's own warning levels, are typos and typed codes.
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
  if (counts.length === 0) throw new Error(`no 30-year loans with a rate in ${String(year)}`);
  const count = (test: (milli: number) => boolean): number =>
    counts.reduce((sum, c) => (test(c.milli) ? sum + c.loans : sum), 0);
  const loans = count(() => true);
  const mode = counts.reduce((top, c) => (c.loans > top.loans ? c : top));
  // The rate at which the running count first reaches a share of the year's loans.
  const at = (share: number): number => {
    let running = 0;
    return counts.find((c) => (running += c.loans) >= share * loans)?.milli ?? mode.milli;
  };
  return {
    year,
    counts,
    loans,
    q1: at(0.25),
    median: at(0.5),
    q3: at(0.75),
    mode,
    eighth: count((milli) => kindOf(milli) === "eighth") / loans,
    under: count((milli) => kindOf(milli) === "under") / loans,
    outside: count((milli) => milli < LOW || milli > HIGH) / loans,
  };
}

/** A rate in thousandths of a point as a percent with no trailing zeros: 6.625%, 6.5%, 5.99%, 7%. */
export const formatRate = (milli: number): string =>
  `${(milli / 1000).toFixed(3).replace(/\.?0+$/, "")}%`;
