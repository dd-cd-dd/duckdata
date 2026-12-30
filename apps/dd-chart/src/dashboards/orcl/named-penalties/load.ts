import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { palette } from "../../../palette";
import {
  TABLE,
  dayOf,
  daySql,
  financialYearOfDay,
  quarterSql,
  read,
  readAny,
  sqlText,
} from "../data";

// Enforcement as the Registrar's statements of accounts print it, the only record of it in the
// lake: the penalties that name a firm (civil_penalties) and each financial year's counts and
// pounds (accounts_years). Both were read by hand from the statements, each figure with its page.

/**
 * What a penalty was for: the two kinds the statements' own words fall into. A penalty for both is
 * of the lobbying kind (`Penalty.both` says so).
 */
export const FAULTS = {
  return: { label: "Return missing or incomplete", colour: palette.categorical[0] },
  lobbying: { label: "Lobbying while not registered", colour: palette.categorical[1] },
} as const;
export type Fault = keyof typeof FAULTS;

/** The most a penalty can be: section 16 of the Transparency of Lobbying Act 2014, not a column. */
export const MAXIMUM_IN_LAW = 7500;

/** The entry of `registrants` whose name is the one a statement gives a penalised firm. */
export interface Entry {
  /** Its name on the register now. */
  readonly name: string;
  /** False where the profile gives a ceasing day. */
  readonly current: boolean;
}

/** One penalty that a statement of accounts names. */
export interface Penalty {
  /** The firm, as the statement names it. */
  readonly firm: string;
  /** The day of the penalty notice, as days since 1970-01-01. */
  readonly day: number;
  /** The financial year the day falls in, as the calendar year it ends in. */
  readonly year: number;
  /** Pounds; none where the statement gives no sum. */
  readonly amount: number | undefined;
  readonly fault: Fault;
  /** True where it was for a return as well as for lobbying: its `fault` is then the lobbying. */
  readonly both: boolean;
  /** The fault in short, as the lake words it. */
  readonly reason: string;
  /** The statement's own sentence. */
  readonly quote: string;
  /** The quarter of the return concerned (year × 4 + quarter − 1), where the fault is one return. */
  readonly returnQuarter: number | undefined;
  /** The statement that names it ("2018-19") and the page of its PDF. */
  readonly statement: string;
  readonly page: number;
  /** The register entry under the same name today; none where no entry, or more than one, has had it. */
  readonly entry: Entry | undefined;
}

/** One financial year of the statements, April to March. */
export interface Year {
  /** The calendar year it ends in: 2020 is 2019-20. */
  readonly year: number;
  /** As the statements write it: "2019-20". */
  readonly label: string;
  /** The statement its figures were read from: its own, or a later one's comparisons. */
  readonly statedIn: string;
  /** False where its own statement is not in the lake, so that nothing could name its penalties. */
  readonly ownStatement: boolean;
  /** Its 1 April and its 31 March, as days. */
  readonly start: number;
  readonly end: number;
  /** Registrants at the 31 March. */
  readonly registrants: number;
  /** Notices of intention to issue a penalty, the step before one; none where no statement says. */
  readonly notices: number | undefined;
  /** Penalties issued, where a statement counts them. */
  readonly counted: number | undefined;
  /** Pounds of penalties received in the year, whenever they were imposed. */
  readonly collected: number;
  /** Pounds of penalties unpaid at the 31 March, where stated. */
  readonly owed: number | undefined;
  /** The penalties issued in the year that a statement names: read as none only with `ownStatement`. */
  readonly named: number;
  /** True where the year's statement sends the reader to the Registrar's website for every penalty. */
  readonly refersToWebsite: boolean;
  /** True where it says that "the bulk" of its notices led to a penalty. */
  readonly saysTheBulk: boolean;
}

/** The years after the last penalty that names a firm. */
export interface Unnamed {
  readonly years: readonly [Year, ...Year[]];
  /** Their notices of intention and pounds collected, added up. */
  readonly notices: number;
  readonly collected: number;
}

export interface Enforcement {
  /** Every named penalty, oldest first. */
  readonly penalties: readonly [Penalty, ...Penalty[]];
  /** Every financial year the statements give figures for, oldest first. */
  readonly years: readonly [Year, ...Year[]];
  /** The firms the penalties name. */
  readonly firms: number;
  /** The sum most often imposed, and how often. */
  readonly usual: { readonly amount: number; readonly times: number };
  /** The largest sum named. */
  readonly largest: number;
  readonly last: Penalty;
  /** None if the latest year names a firm. */
  readonly unnamed: Unnamed | undefined;
}

/**
 * The year of a penalty with no sum, where the statements count that year's penalties as one and
 * name no other in it: the pounds collected in it are then the nearest thing to its sum.
 */
export const soleYearOf = (e: Enforcement, p: Penalty): Year | undefined =>
  p.amount === undefined
    ? e.years.find((y) => y.year === p.year && y.counted === 1 && y.named === 1)
    : undefined;

const stated = (value: number): number | undefined => (Number.isNaN(value) ? undefined : value);
/** The kind of a fault from its words in the lake; lobbying where they give both. */
function faultOf(lobbying: boolean, returns: boolean, reason: string): Fault {
  if (lobbying) return "lobbying";
  if (returns) return "return";
  throw new Error(`No kind of fault in “${reason}”`);
}
const NO_QUARTER = -1;
/** A SQL pattern for `phrase` however the PDF's lines break it. */
const words = (phrase: string): string => sqlText(phrase.replaceAll(" ", "\\s+"));

/** The 16 named penalties, the 12 years, and what each year's statement says of its penalties. */
export async function loadEnforcement(): Promise<Enforcement> {
  const [penaltyRows, yearRows, wordRows] = await Promise.all([
    read<{
      firm: Utf8;
      day: Int32;
      statement: Utf8;
      page: Int32;
      amount: Float64;
      lobbying: Bool;
      returns: Bool;
      reason: Utf8;
      quote: Utf8;
      return_quarter: Int32;
      entry: Utf8;
      current: Bool;
    }>(
      `select p.firm_name as firm, ${daySql("p.issued_on")} as day, p.financial_year as statement,
  p.page_no::int as page, coalesce(p.amount_gbp::double, 'nan') as amount,
  p.reason ilike '%lobbying%' as lobbying, p.reason ilike '%return%' as returns, p.reason, p.quote,
  coalesce(${quarterSql("p.return_quarter_start")}, ${String(NO_QUARTER)}) as return_quarter,
  coalesce(g.registrant_name, '') as entry, coalesce(g.status = 'current', false) as current
from ${TABLE.civil_penalties} p
left join ${TABLE.registrants} g using (registrant_id)
order by p.issued_on, p.firm_name`,
      "named penalties",
    ),
    read<{
      year: Int32;
      label: Utf8;
      stated_in: Utf8;
      end_day: Int32;
      registrants: Int32;
      notices: Float64;
      counted: Float64;
      collected: Int32;
      owed: Float64;
    }>(
      `select year(year_end)::int as year, financial_year as label, stated_in,
  ${daySql("year_end")} as end_day, registrants::int as registrants, coalesce(notices_of_intention::double, 'nan') as notices,
  coalesce(penalties_issued::double, 'nan') as counted, penalties_collected_gbp::int as collected,
  coalesce(penalties_owed_gbp::double, 'nan') as owed
from ${TABLE.accounts_years}
order by year_end`,
      "statements of accounts",
    ),
    readAny<{ label: Utf8; website: Bool; bulk: Bool }>(
      `select financial_year as label,
  bool_or(regexp_matches(page_text, ${words("details of all civil penalties are published")}, 'i')) as website,
  bool_or(regexp_matches(page_text, ${words("the bulk of which resulted in a penalty")}, 'i')) as bulk
from ${TABLE.accounts_pages}
group by financial_year`,
    ),
  ]);

  const penalties = penaltyRows.map((p): Penalty => ({
    firm: p.firm,
    day: p.day,
    year: financialYearOfDay(p.day),
    amount: stated(p.amount),
    fault: faultOf(p.lobbying, p.returns, p.reason),
    both: p.lobbying && p.returns,
    reason: p.reason,
    quote: p.quote,
    returnQuarter: p.return_quarter === NO_QUARTER ? undefined : p.return_quarter,
    statement: p.statement,
    page: p.page,
    entry: p.entry === "" ? undefined : { name: p.entry, current: p.current },
  }));
  const saying = new Map(wordRows.map((w) => [w.label, w]));
  const years = yearRows.map((y): Year => ({
    year: y.year,
    label: y.label,
    statedIn: y.stated_in,
    ownStatement: y.stated_in === y.label,
    start: dayOf(y.year - 1, 4, 1),
    end: y.end_day,
    registrants: y.registrants,
    notices: stated(y.notices),
    counted: stated(y.counted),
    collected: y.collected,
    owed: stated(y.owed),
    named: penalties.filter((p) => p.year === y.year).length,
    refersToWebsite: saying.get(y.label)?.website ?? false,
    saysTheBulk: saying.get(y.label)?.bulk ?? false,
  }));
  const [firstPenalty, ...laterPenalties] = penalties;
  const [firstYear, ...laterYears] = years;
  if (firstPenalty === undefined || firstYear === undefined)
    throw new Error("No enforcement in the statements of accounts");

  const last = laterPenalties.at(-1) ?? firstPenalty;
  const amounts = penalties.flatMap((p) => (p.amount === undefined ? [] : [p.amount]));
  const times = (amount: number): number => amounts.filter((a) => a === amount).length;
  const usual = amounts.reduce((best, a) => (times(a) > times(best) ? a : best), amounts[0] ?? 0);
  const [firstUnnamed, ...laterUnnamed] = years.filter((y) => y.year > last.year);
  const unnamedYears = firstUnnamed === undefined ? [] : [firstUnnamed, ...laterUnnamed];
  return {
    penalties: [firstPenalty, ...laterPenalties],
    years: [firstYear, ...laterYears],
    firms: new Set(penalties.map((p) => p.firm)).size,
    usual: { amount: usual, times: times(usual) },
    largest: Math.max(...amounts),
    last,
    unnamed:
      firstUnnamed === undefined
        ? undefined
        : {
            years: [firstUnnamed, ...laterUnnamed],
            notices: unnamedYears.reduce((sum, y) => sum + (y.notices ?? 0), 0),
            collected: unnamedYears.reduce((sum, y) => sum + y.collected, 0),
          },
  };
}
