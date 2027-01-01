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

/** Every month that has both rates, in date order; a month still under way has no FEDFUNDS yet. */
export async function loadRates(): Promise<[Month, ...Month[]]> {
  const [head, ...rest] = await query<{ month: Int32; mortgage: Float64; funds: Float64 }>(
    `select (year(date) * 12 + month(date) - 1)::int as month,
  avg(value) filter (series_id = 'MORTGAGE30US') as mortgage,
  avg(value) filter (series_id = 'FEDFUNDS') as funds
from lake.data.fred.series.observations
where series_id in ('MORTGAGE30US', 'FEDFUNDS') and latest
group by 1
having mortgage is not null and funds is not null
order by 1`,
  );
  if (head === undefined)
    throw new Error("lake.data.fred.series.observations has no months with both rates");
  return [head, ...rest];
}
