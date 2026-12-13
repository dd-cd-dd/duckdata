import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { isLenderKind, kindSql, loadLatestYear } from "../data";
import { DIMS, type Cell, type Dim, type Products } from "./model";

/** The value of `dim` named `raw`, which must be one of its values: a query that drifts from the contract fails loudly. */
function pick<D extends Dim>(dim: D, raw: string): Cell[D] {
  const value = DIMS[dim].values.find((v) => v.key === raw);
  if (value === undefined) throw new Error(`products-by-lender: ${dim} has no value ${raw}`);
  return value.key;
}

/**
 * The latest year's originated loans as a cube of lender type by lien, structure, government
 * backing, purpose, buyer and business use, every combination with at least one loan (about 2,100
 * rows, which serve every cut client-side). Reads that year's lei, action_taken, purchaser_type,
 * loan_type, loan_purpose, lien_status, reverse_mortgage, open_end_line_of_credit,
 * business_or_commercial_purpose and loan_id from loans, intro_rate_period_status and
 * loan_term_months from repayment_terms (its row groups are nearly free) and the filers' agency and
 * name: about 19 MB in about 290 requests, a few seconds cold.
 *
 * A null product flag means the lender used its partial exemption: the loan is 'unknown', never
 * closed-end or personal, and an exempt intro rate period (which comes with an exempt term) is
 * unknown too, not fixed. A fixed-rate loan filed with no term (not applicable: about 6K in 2025,
 * most of them non-banks') is a fixed loan of another term, as that value's gloss says.
 * Loans are counted per lender before the filers are joined on, so the join is over a few thousand
 * rows, not millions. Originated only: a loan bought can be another filer's origination, counted
 * twice.
 */
export async function loadProducts(): Promise<Products> {
  const year = await loadLatestYear();
  const y = String(year);
  const rows = await fetched<{
    kind: Utf8;
    lien: Utf8;
    structure: Utf8;
    type: Utf8;
    purpose: Utf8;
    buyer: Utf8;
    business: Utf8;
    loans: Float64;
  }>(
    `with o as (
  select l.lei, l.lien_status as lien, l.loan_type as type,
    case l.loan_purpose when 'not_applicable' then 'other_purpose' else l.loan_purpose end as purpose,
    case when l.open_end_line_of_credit is null or l.reverse_mortgage is null then 'unknown'
      when l.reverse_mortgage then 'reverse'
      when l.open_end_line_of_credit then 'line'
      when r.intro_rate_period_status = 'exempt' then 'unknown'
      when r.intro_rate_period_status = 'reported' then 'adjustable'
      when r.loan_term_months is null then 'fixed_other'
      when r.loan_term_months in (360, 361) then 'fixed_30'
      when r.loan_term_months = 180 then 'fixed_15'
      else 'fixed_other' end as structure,
    case l.purchaser_type when 'not_sold_in_year' then 'not_sold'
      when 'fannie_mae' then 'fannie_freddie' when 'freddie_mac' then 'fannie_freddie'
      when 'ginnie_mae' then 'ginnie_mae' when 'private_securitizer' then 'private_securitizer'
      when 'commercial_or_savings_bank' then 'lender' when 'credit_union_mortgage_or_finance_company' then 'lender'
      else 'other' end as buyer,
    case l.business_or_commercial_purpose when true then 'business' when false then 'personal' else 'unknown' end as business,
    count(*) as n
  from lake.data.ffiec.hmda.loans l
  join lake.data.ffiec.hmda.repayment_terms r on r.activity_year = ${y} and r.loan_id = l.loan_id
  where l.activity_year = ${y} and l.action_taken = 'originated'
  group by all
)
select ${kindSql("f.agency", "f.respondent_name")} as kind, o.lien, o.structure, o.type, o.purpose, o.buyer, o.business,
  sum(o.n)::double as loans
from o join lake.data.ffiec.hmda.filers f on f.activity_year = ${y} and f.lei = o.lei
group by all`,
    { by: "activity_year", values: [year] },
  );
  const cells = rows.map((r): Cell => {
    if (!isLenderKind(r.kind)) throw new Error(`products-by-lender: no lender type ${r.kind}`);
    return {
      kind: r.kind,
      lien: pick("lien", r.lien),
      structure: pick("structure", r.structure),
      type: pick("type", r.type),
      purpose: pick("purpose", r.purpose),
      buyer: pick("buyer", r.buyer),
      business: pick("business", r.business),
      loans: r.loans,
    };
  });
  return { year, cells, loans: cells.reduce((sum, c) => sum + c.loans, 0) };
}
