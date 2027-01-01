import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { isLenderKind, KIND_SQL, loadLatestYear } from "../data";
import { DIMS, type Cell, type Dim, type Products } from "./model";

const KNOWN = new Set(Object.values(DIMS).flatMap(({ values }) => Object.keys(values)));

/**
 * The latest year's originated loans by lender type and product, few enough combinations to serve
 * every cut. Originated only: a loan bought can be another filer's origination, counted twice.
 *
 * A null flag or an exempt rate period is the lender's partial exemption, so the loan is 'unknown',
 * never closed-end, fixed or personal. Loans are counted per lender before the filers are joined on,
 * so that join is over thousands of rows, not millions.
 */
export async function loadProducts(): Promise<Products> {
  const year = await loadLatestYear();
  const rows = await fetched<Record<Dim, Utf8> & { loans: Float64 }>(
    `with o as (
  select lei, lien_status as lien, loan_type as type,
    if(loan_purpose = 'not_applicable', 'other_purpose', loan_purpose) as purpose,
    case when open_end_line_of_credit is null or reverse_mortgage is null then 'unknown'
      when reverse_mortgage then 'reverse'
      when open_end_line_of_credit then 'line'
      when intro_rate_period_status = 'exempt' then 'unknown'
      when intro_rate_period_status = 'reported' then 'adjustable'
      when loan_term_months in (360, 361) then 'fixed_30'
      when loan_term_months = 180 then 'fixed_15'
      else 'fixed_other' end as structure,
    case when purchaser_type in ('fannie_mae', 'freddie_mac') then 'fannie_freddie'
      when purchaser_type in ('commercial_or_savings_bank', 'credit_union_mortgage_or_finance_company') then 'lender'
      when purchaser_type in ('ginnie_mae', 'private_securitizer', 'not_sold_in_year') then purchaser_type
      else 'other' end as buyer,
    case business_or_commercial_purpose when true then 'business' when false then 'personal' else 'unknown' end as business,
    count(*) as n
  -- fetched() reads both as read_parquet(), so one needs a name.
  from lake.data.ffiec.hmda.loans
  join lake.data.ffiec.hmda.repayment_terms r using (activity_year, loan_id)
  where activity_year = ${String(year)} and action_taken = 'originated'
  group by all
)
select ${KIND_SQL} as kind, lien, structure, type, purpose, buyer, business,
  sum(n)::double as loans
from o join lake.data.ffiec.hmda.filers using (lei)
where activity_year = ${String(year)}
group by all`,
    { by: "activity_year", values: [year] },
  );
  const cells = rows.map(({ kind, loans, ...product }): Cell => {
    const odd = Object.values(product).find((value) => !KNOWN.has(value));
    if (!isLenderKind(kind) || odd !== undefined)
      throw new Error(`products-by-lender: no label for ${odd ?? kind}`);
    return { ...product, kind, loans };
  });
  return { year, cells };
}
