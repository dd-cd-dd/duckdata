import type { Bool, Float64, Int32, Null } from "apache-arrow";
import { query } from "../../../access";

type Nullable = Float64 | Null;

/**
 * Every month's rates in percent: the share of the sample collected by the first print (c1) and by
 * the revisions one and two months later (c2, c3), for total nonfarm; and the private response rate
 * at the second revision (rr), lower because it keeps refusals in its denominator.
 *
 * a1 to a3 are the 12-month averages of c1 to c3, where at least 6 of the 12 months have a rate: the
 * first months and the 2025 lapse in appropriations miss some. Each stops at its rate's last month.
 */
export const loadSurvey = () =>
  query<{
    /** Months since January of year 0. */
    month: Int32;
    c1: Nullable;
    c2: Nullable;
    c3: Nullable;
    rr: Nullable;
    a1: Nullable;
    a2: Nullable;
    a3: Nullable;
    /** a1 averages 11 months or more, so it can be the peak. */
    full: Bool;
  }>(`with rates as (
  select date, collection_rate_first_closing_pct as c1, collection_rate_second_closing_pct as c2,
    collection_rate_third_closing_pct as c3, private_response_rate_third_closing_pct as rr
  from lake.data.bls.ces.collection_rates
)
select (year(date) * 12 + month(date) - 1)::int as month, c1, c2, c3, rr,
  if(count(c1) over past >= 6 and count(c1) over rest > 0, avg(c1) over past, null) as a1,
  if(count(c2) over past >= 6 and count(c2) over rest > 0, avg(c2) over past, null) as a2,
  if(count(c3) over past >= 6 and count(c3) over rest > 0, avg(c3) over past, null) as a3,
  count(c1) over past >= 11 as "full"
from rates
window past as (order by date range between interval 11 month preceding and current row),
  rest as (order by date rows between current row and unbounded following)
order by date`);
export type Month = Awaited<ReturnType<typeof loadSurvey>>[number];
