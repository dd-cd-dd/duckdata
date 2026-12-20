import type { Float64, Int32 } from "apache-arrow";
import { query } from "../../../access";
import { palette } from "../../../palette";

/** The two size groups the Fed splits commercial banks into; "all banks" is their weighted mix. */
export type Group = "large" | "other";
export const GROUPS: readonly Group[] = ["large", "other"];

export const NAMES: Readonly<Record<Group, string>> = {
  large: "100 largest banks",
  other: "All other banks",
};

/** Blue for the big banks, whose crisis was the larger: it shows better on the background than yellow. */
export const COLORS: Readonly<Record<Group, string>> = {
  large: palette.categorical[0],
  other: palette.categorical[1],
};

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
 * The four seasonally adjusted series (the N-suffixed ids are their unadjusted twins), today's
 * value of each quarter only (`latest`: each value has about five published versions), averaged
 * into calendar years over the quarters that have all four. The ids prune the read to a few row
 * groups of three columns; 4 x 143 values come back as 36 rows.
 */
export async function loadYears(): Promise<[Year, ...Year[]]> {
  const rows = await query<{
    year: Int32;
    quarters: Int32;
    large_dq: Float64;
    large_co: Float64;
    other_dq: Float64;
    other_co: Float64;
  }>(
    `with quarterly as (
  select date,
    max(value) filter (series_id = 'DRSFRMT100S') as large_dq,
    max(value) filter (series_id = 'CORSFRMT100S') as large_co,
    max(value) filter (series_id = 'DRSFRMOBS') as other_dq,
    max(value) filter (series_id = 'CORSFRMOBS') as other_co
  from lake.data.fred.series.observations
  where latest and value is not null
    and series_id in ('DRSFRMT100S', 'CORSFRMT100S', 'DRSFRMOBS', 'CORSFRMOBS')
  group by date
  having count(*) = 4
)
select year(date)::int as year, count(*)::int as quarters,
  avg(large_dq) as large_dq, avg(large_co) as large_co,
  avg(other_dq) as other_dq, avg(other_co) as other_co
from quarterly
group by year
order by year`,
  );
  const [head, ...rest] = rows.map((r): Year => ({
    year: r.year,
    quarters: r.quarters,
    large: { delinquency: r.large_dq, chargeOff: r.large_co },
    other: { delinquency: r.other_dq, chargeOff: r.other_co },
  }));
  if (head === undefined) throw new Error("lake.data.fred.series.observations has no quarters");
  return [head, ...rest];
}

/** What the caption says. */
export interface Story {
  /** Each group's worst year for each rate. */
  readonly peaks: Readonly<Record<Group, Readonly<Record<keyof Rates, Year>>>>;
  /**
   * The big banks' worst charge-off year, and the year after their delinquency peak whose
   * delinquency came closest to it: the same arrears, far smaller losses.
   */
  readonly echo: { readonly crest: Year; readonly later: Year } | undefined;
}

export function tell(years: readonly [Year, ...Year[]]): Story {
  const peak = (g: Group, rate: keyof Rates): Year =>
    years.reduce((best, y) => (y[g][rate] > best[g][rate] ? y : best), years[0]);
  const peaks = {
    large: { delinquency: peak("large", "delinquency"), chargeOff: peak("large", "chargeOff") },
    other: { delinquency: peak("other", "delinquency"), chargeOff: peak("other", "chargeOff") },
  };
  const crest = peaks.large.chargeOff;
  const later = years
    .filter((y) => y.year > peaks.large.delinquency.year)
    .reduce<Year | undefined>(
      (best, y) =>
        best === undefined ||
        Math.abs(y.large.delinquency - crest.large.delinquency) <
          Math.abs(best.large.delinquency - crest.large.delinquency)
          ? y
          : best,
      undefined,
    );
  return { peaks, echo: later === undefined ? undefined : { crest, later } };
}
