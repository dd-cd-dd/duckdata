import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { kindSql } from "../data";
import type { Row } from "./model";

/** The filers table by year, lender type and size band. */
export const loadFilings = (): Promise<readonly Row[]> =>
  fetched<{ year: Int32; kind: Utf8; size: Utf8; lenders: Int32; records: Float64 }>(
    `select activity_year::int as year, ${kindSql("agency", "respondent_name")} as kind,
  case when lar_count < 100 then 'under_100' when lar_count < 500 then '100_499'
    when lar_count < 5000 then '500_4999' when lar_count < 50000 then '5000_49999' else '50000_up' end as size,
  count(*)::int as lenders, sum(lar_count)::double as records
from lake.data.ffiec.hmda.filers group by all order by year`,
  );

/**
 * Every record by year and what became of it. A preapproval request is a record only when it is
 * denied or approved and not taken up, and goes with the applications of that outcome.
 */
export const loadActions = (): Promise<readonly Row[]> =>
  fetched<{ year: Int32; action: Utf8; lenders: Int32; records: Float64 }>(
    `select activity_year::int as year, case action_taken when 'closed_incomplete' then 'withdrawn'
    else replace(action_taken, 'preapproval_', '') end as action,
  0 as lenders, count(*)::double as records
from lake.data.ffiec.hmda.loans group by all order by year`,
  );
