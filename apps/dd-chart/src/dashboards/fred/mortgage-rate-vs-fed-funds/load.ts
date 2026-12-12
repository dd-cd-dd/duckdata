import type { Float64, Int32 } from "apache-arrow";
import { query } from "../../../access";

/** One calendar month in which both rates were published. */
export interface Month {
  /** Months since January of year 0 (year × 12 + month − 1), so months subtract to a span. */
  readonly month: number;
  /** MORTGAGE30US: the mean of that month's weekly Freddie Mac survey rates, percent. */
  readonly mortgage: number;
  /** FEDFUNDS: the monthly effective federal funds rate, percent. */
  readonly funds: number;
}

/**
 * The 30-year fixed mortgage rate against the effective federal funds rate, every month both exist
 * (April 1971 on), in date order. The weekly mortgage survey is averaged to months in SQL so it
 * meets the monthly policy rate on one grain; DFF, the daily policy rate, would cost 30 times the
 * rows for the same monthly answer. Both ids sit in row groups the series_id sort prunes to, and
 * `latest` keeps one version of each value, so this reads well under 1 MB.
 */
export async function loadRates(): Promise<[Month, ...Month[]]> {
  const rows = await query<{ month: Int32; mortgage: Float64; funds: Float64 }>(
    `select (year(date) * 12 + month(date) - 1)::int as month,
  avg(value) filter (series_id = 'MORTGAGE30US') as mortgage,
  avg(value) filter (series_id = 'FEDFUNDS') as funds
from lake.data.fred.series.observations
where series_id in ('MORTGAGE30US', 'FEDFUNDS') and latest and value is not null
group by 1
having count(*) filter (series_id = 'MORTGAGE30US') > 0 and count(*) filter (series_id = 'FEDFUNDS') > 0
order by 1`,
  );
  const [head, ...rest] = rows;
  if (head === undefined)
    throw new Error("lake.data.fred.series.observations has no months with both rates");
  return [head, ...rest];
}
