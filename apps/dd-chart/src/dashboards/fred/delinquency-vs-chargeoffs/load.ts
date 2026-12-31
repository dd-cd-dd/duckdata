import type { Float64, Int32 } from "apache-arrow";
import { query } from "../../../access";
import { palette } from "../../../palette";

/** One of the two size groups the Fed splits commercial banks into; "all banks" is their weighted mix. */
export interface Group {
  readonly key: "large" | "other";
  readonly name: string;
  readonly color: string;
}
export const GROUPS: readonly Group[] = [
  { key: "large", name: "100 largest banks", color: palette.categorical[0] },
  { key: "other", name: "All other banks", color: palette.categorical[1] },
];

/** One group's two rates, percent of its single-family mortgage loans, averaged over a year. */
export interface Rates {
  readonly delinquency: number;
  readonly chargeOff: number;
}

/** One calendar year, both groups; `quarters` is how many of its quarters are published (1 to 4). */
export interface Year {
  readonly year: number;
  readonly quarters: number;
  readonly large: Rates;
  readonly other: Rates;
}

/** "2026, Q1 to Q3" for a year still in progress, else "2009". */
export const yearLabel = (y: Year): string =>
  y.quarters === 4
    ? String(y.year)
    : `${String(y.year)}, ${y.quarters === 1 ? "Q1" : `Q1 to Q${String(y.quarters)}`}`;

/**
 * The four seasonally adjusted series (the N-suffixed ids are their unadjusted twins), today's value
 * of each quarter, averaged into calendar years. The ids prune the read to a few row groups.
 */
export async function loadYears(): Promise<readonly Year[]> {
  const rows = await query<{
    year: Int32;
    quarters: Int32;
    large_dq: Float64;
    large_co: Float64;
    other_dq: Float64;
    other_co: Float64;
  }>(
    `select year(date)::int as year, count(distinct date)::int as quarters,
  avg(value) filter (series_id = 'DRSFRMT100S') as large_dq,
  avg(value) filter (series_id = 'CORSFRMT100S') as large_co,
  avg(value) filter (series_id = 'DRSFRMOBS') as other_dq,
  avg(value) filter (series_id = 'CORSFRMOBS') as other_co
from lake.data.fred.series.observations
where latest and series_id in ('DRSFRMT100S', 'CORSFRMT100S', 'DRSFRMOBS', 'CORSFRMOBS')
group by year
order by year`,
  );
  const years = rows.map((r): Year => ({
    year: r.year,
    quarters: r.quarters,
    large: { delinquency: r.large_dq, chargeOff: r.large_co },
    other: { delinquency: r.other_dq, chargeOff: r.other_co },
  }));
  if (years.length === 0) throw new Error("lake.data.fred.series.observations has no quarters");
  return years;
}
