import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";

/** The best-priced Optimal Blue bucket: conforming 30-year fixed, LTV ≤ 80, FICO 740 or more. */
export const BENCHMARK = "OBMMIC30YFLVLE80FGE740";

/** One Optimal Blue index in one quarter, from the days both it and the benchmark priced. */
export interface QuarterRow {
  readonly id: string;
  readonly year: number;
  /** 1 to 4. */
  readonly quarter: number;
  /** Mean of the index's daily rate, in percent. */
  readonly rate: number;
  /** Mean of the index's daily rate less the benchmark's that day, in basis points. */
  readonly spread: number;
  /** Mean of the benchmark's daily rate over the same days, in percent. */
  readonly base: number;
  /** Days priced, so years can be weighted by them. */
  readonly days: number;
}

/**
 * Quarterly means of every Optimal Blue 30-year index's daily spread over the benchmark, computed in
 * SQL. The ids share the OBMMI prefix, and observations is sorted by series_id, so the filter reads
 * one or two row groups (≈ 55k versions). `latest` keeps today's value of each day; nulls are
 * holidays. The 15-year index (it prices the term, not the borrower) and the non-adjusted
 * conforming variant are left out.
 */
export async function loadSpreads(): Promise<QuarterRow[]> {
  const rows = await query<{
    id: Utf8;
    year: Int32;
    quarter: Int32;
    rate: Float64;
    spread: Float64;
    base: Float64;
    days: Int32;
  }>(
    `with o as (
  select series_id, date, value
  from lake.data.fred.series.observations
  where series_id like 'OBMMI%' and latest and value is not null
)
select o.series_id as id, year(o.date)::int as year, quarter(o.date)::int as quarter,
  avg(o.value)::double as rate, avg((o.value - b.value) * 100)::double as spread,
  avg(b.value)::double as base, count(*)::int as days
from o join o as b on b.date = o.date and b.series_id = '${BENCHMARK}'
where o.series_id not in ('OBMMIC15YF', 'OBMMIC30YFNA')
group by all
order by id, year, quarter`,
  );
  if (!rows.some((r) => r.id === BENCHMARK))
    throw new Error(`lake.data.fred.series.observations has no ${BENCHMARK} values`);
  return rows;
}
