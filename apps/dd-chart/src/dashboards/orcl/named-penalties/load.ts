import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { RCL, daySql, financialYearOfDay, once, read } from "../data";
import { firmShort } from "../format";

// Enforcement as the Registrar's statements of accounts print it, the only record of it in the data.

/** One penalty that a statement of accounts names. */
export interface Penalty {
  /** The firm, as the statement names it, and its short name for a label. */
  readonly firm: string;
  readonly short: string;
  readonly day: number;
  /** The financial year the day falls in, as the calendar year it ends in. */
  readonly year: number;
  /** Pounds; none where the statement gives no sum. */
  readonly amount: number | undefined;
  readonly reason: string;
  /** The statement that names it ("2018-19") and the page of its PDF. */
  readonly statement: string;
  readonly page: number;
}

/** One financial year of the statements, April to March. */
export interface Year {
  /** The calendar year it ends in: 2020 is 2019-20. */
  readonly year: number;
  /** The statement its figures are from: its own or, where that is not held, a later one's comparisons. */
  readonly statedIn: string;
  readonly ownStatement: boolean;
  /** Pounds of penalties received in the year, whenever they were imposed. */
  readonly collected: number;
  /** Penalties issued, and notices of intention to issue one, the step before; none where no statement says. */
  readonly issued: number | undefined;
  readonly notices: number | undefined;
  /** True after the last year whose statement names a firm. */
  readonly silent: boolean;
  /** True where its statement says that details of all penalties are on the Registrar's website. */
  readonly website: boolean;
}

export interface Enforcement {
  /** Every named penalty, oldest first. */
  readonly penalties: readonly Penalty[];
  /** Every financial year the statements give figures for, oldest first. */
  readonly years: readonly Year[];
  /** The sum most often imposed, and how often. */
  readonly usual: { readonly amount: number; readonly times: number };
}

/** A count or sum that a null left SQL as NaN. */
const stated = (value: number): number | undefined => (Number.isNaN(value) ? undefined : value);

export const loadEnforcement = once(async (): Promise<Enforcement> => {
  const [penaltyRows, yearRows] = await Promise.all([
    read<{
      firm: Utf8;
      day: Int32;
      amount: Float64;
      reason: Utf8;
      statement: Utf8;
      page: Int32;
    }>(
      `select firm_name as firm, ${daySql("issued_on")} as day, coalesce(amount_gbp::double, 'nan') as amount,
  reason, financial_year as statement, page_no as page
from ${RCL}.civil_penalties
order by day, firm`,
      "named penalties",
    ),
    read<{
      year: Int32;
      statedIn: Utf8;
      ownStatement: Bool;
      collected: Int32;
      issued: Float64;
      notices: Float64;
      silent: Bool;
      website: Bool;
    }>(
      `select year(year_end)::int as year, stated_in as "statedIn", stated_in = financial_year as "ownStatement",
  penalties_collected_gbp::int as collected, coalesce(penalties_issued::double, 'nan') as issued,
  coalesce(notices_of_intention::double, 'nan') as notices,
  financial_year > (select max(financial_year) from ${RCL}.civil_penalties) as silent,
  financial_year in (
    select financial_year from ${RCL}.accounts_pages
    where regexp_matches(page_text, 'details\\s+of\\s+all\\s+civil\\s+penalties', 'i')
  ) as website
from ${RCL}.accounts_years
order by year`,
      "statements of accounts",
    ),
  ]);
  const penalties = penaltyRows.map((p): Penalty => ({
    ...p,
    short: firmShort(p.firm),
    year: financialYearOfDay(p.day),
    amount: stated(p.amount),
  }));
  const amounts = penalties.flatMap((p) => p.amount ?? []);
  const times = (amount: number): number => amounts.filter((a) => a === amount).length;
  const usual = amounts.reduce((best, a) => (times(a) > times(best) ? a : best));
  return {
    penalties,
    years: yearRows.map((y): Year => ({
      ...y,
      issued: stated(y.issued),
      notices: stated(y.notices),
    })),
    usual: { amount: usual, times: times(usual) },
  };
});
