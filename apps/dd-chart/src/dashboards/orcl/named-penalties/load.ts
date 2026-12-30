import type { Float64, Int32, Utf8 } from "apache-arrow";
import { TABLE, dayOf, daySql, financialYearOfDay, once, read, readAny, sqlText } from "../data";
import { firmShort, formatCount } from "../format";

// Enforcement as the Registrar's statements of accounts print it, the only record of it in the
// data: the penalties that name a firm (civil_penalties, each with its page and the statement's own
// sentence) and each financial year's pounds and notices (accounts_years). accounts_pages is read
// for the one sentence that sends the reader to the Registrar's website.

/** One penalty that a statement of accounts names. */
export interface Penalty {
  /** The firm, as the statement names it, and its short name for a label. */
  readonly firm: string;
  readonly short: string;
  /** The day of the penalty notice, as days since 1970-01-01. */
  readonly day: number;
  /** The financial year the day falls in, as the calendar year it ends in. */
  readonly year: number;
  /** Pounds; none where the statement gives no sum. */
  readonly amount: number | undefined;
  /** What it was for, in short. */
  readonly reason: string;
  /** The statement's own sentence. */
  readonly quote: string;
  /** The statement that names it ("2018-19"), the year that statement ends in, and the page of its PDF. */
  readonly statement: string;
  readonly stated: number;
  readonly page: number;
}

/** One financial year of the statements, April to March. */
export interface Year {
  /** The calendar year it ends in: 2020 is 2019-20. */
  readonly year: number;
  /** As the statements write it: "2019-20". */
  readonly label: string;
  /** The statement its figures were read from: its own, or a later one's comparisons. */
  readonly statedIn: string;
  /** False where its own statement is not held, so that nothing could name its penalties. */
  readonly ownStatement: boolean;
  /** Its 1 April and its 31 March, as days. */
  readonly start: number;
  readonly end: number;
  /** Pounds of penalties received in the year, whenever they were imposed. */
  readonly collected: number;
  /** Notices of intention to issue a penalty, the step before one; none where no statement says. */
  readonly notices: number | undefined;
  /** The penalties issued in the year that a statement names. */
  readonly named: number;
  /** True where the year's statement says that details of all penalties are on the Registrar's website. */
  readonly website: boolean;
}

/** The years after the last one whose statement names a firm. */
export interface Silent {
  readonly years: readonly [Year, ...Year[]];
  /** Their pounds collected and their notices of intention, added up. */
  readonly collected: number;
  readonly notices: number;
  /** Those whose statement points to the Registrar's website, and the sentence of the first that does; none if none does. */
  readonly website:
    | { readonly years: readonly [Year, ...Year[]]; readonly sentence: string }
    | undefined;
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
  /** The reason most often given, and how often. */
  readonly usualReason: { readonly reason: string; readonly times: number };
  /** The sums named, added up. */
  readonly namedPounds: number;
  /** None if the latest year names a firm. */
  readonly silent: Silent | undefined;
}

/** A small count in words, as a sentence or a label wants it: "ten", "16". */
export const inWords = (n: number): string =>
  ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] ??
  formatCount(n);

/** The sentence of four statements, however the PDF's lines break it. */
const WEBSITE = "details of all civil penalties are published".replaceAll(" ", "\\s+");

/** The 16 named penalties, the 12 years, and which statements point to the website. */
export const loadEnforcement = once(async (): Promise<Enforcement> => {
  const [penaltyRows, yearRows, websiteRows] = await Promise.all([
    read<{
      firm: Utf8;
      day: Int32;
      statement: Utf8;
      stated: Int32;
      page: Int32;
      amount: Float64;
      reason: Utf8;
      quote: Utf8;
    }>(
      `select p.firm_name as firm, ${daySql("p.issued_on")} as day, p.financial_year as statement,
  year(y.year_end)::int as stated, p.page_no::int as page,
  coalesce(p.amount_gbp::double, 'nan') as amount, p.reason, p.quote
from ${TABLE.civil_penalties} p
join ${TABLE.accounts_years} y on y.financial_year = p.financial_year
order by p.issued_on, p.firm_name`,
      "named penalties",
    ),
    read<{
      year: Int32;
      label: Utf8;
      stated_in: Utf8;
      end_day: Int32;
      collected: Int32;
      notices: Float64;
    }>(
      `select year(year_end)::int as year, financial_year as label, stated_in,
  ${daySql("year_end")} as end_day, penalties_collected_gbp::int as collected,
  coalesce(notices_of_intention::double, 'nan') as notices
from ${TABLE.accounts_years}
order by year_end`,
      "statements of accounts",
    ),
    readAny<{ label: Utf8; sentence: Utf8 }>(
      `select financial_year as label,
  any_value(regexp_replace(trim(regexp_extract(page_text, ${sqlText(`[^.]*${WEBSITE}[^.]*\\.`)}, 0, 'i')), '\\s+', ' ', 'g')) as sentence
from ${TABLE.accounts_pages}
where regexp_matches(page_text, ${sqlText(WEBSITE)}, 'i')
group by financial_year
order by financial_year`,
    ),
  ]);

  const penalties = penaltyRows.map((p): Penalty => ({
    firm: p.firm,
    short: firmShort(p.firm),
    day: p.day,
    year: financialYearOfDay(p.day),
    amount: Number.isNaN(p.amount) ? undefined : p.amount,
    reason: p.reason,
    quote: p.quote,
    statement: p.statement,
    stated: p.stated,
    page: p.page,
  }));
  const years = yearRows.map((y): Year => ({
    year: y.year,
    label: y.label,
    statedIn: y.stated_in,
    ownStatement: y.stated_in === y.label,
    start: dayOf(y.year - 1, 4, 1),
    end: y.end_day,
    collected: y.collected,
    notices: Number.isNaN(y.notices) ? undefined : y.notices,
    named: penalties.filter((p) => p.year === y.year).length,
    website: websiteRows.some((w) => w.label === y.label),
  }));
  const [firstPenalty, ...laterPenalties] = penalties;
  const [firstYear, ...laterYears] = years;
  if (firstPenalty === undefined || firstYear === undefined)
    throw new Error("No enforcement in the statements of accounts");

  /** The value of `values` met most often, the first of them on a tie. */
  const mostOften = <T>(first: T, values: readonly T[]): { value: T; times: number } => {
    const times = (value: T): number => values.filter((v) => v === value).length;
    const value = values.reduce((best, v) => (times(v) > times(best) ? v : best), first);
    return { value, times: times(value) };
  };
  const amounts = penalties.flatMap((p) => (p.amount === undefined ? [] : [p.amount]));
  const usual = mostOften(amounts[0] ?? 0, amounts);
  const usualReason = mostOften(
    firstPenalty.reason,
    penalties.map((p) => p.reason),
  );
  // Silent from the year after the last statement that names a firm, whenever its penalties were issued.
  const lastNamed = Math.max(...penalties.map((p) => p.stated));
  const [firstSilent, ...laterSilent] = years.filter((y) => y.year > lastNamed);
  const silentYears = firstSilent === undefined ? [] : [firstSilent, ...laterSilent];
  const [firstWebsite, ...laterWebsite] = silentYears.filter((y) => y.website);
  const sentence = websiteRows.find((w) => w.label === firstWebsite?.label)?.sentence;
  return {
    penalties: [firstPenalty, ...laterPenalties],
    years: [firstYear, ...laterYears],
    firms: new Set(penalties.map((p) => p.firm)).size,
    usual: { amount: usual.value, times: usual.times },
    usualReason: { reason: usualReason.value, times: usualReason.times },
    namedPounds: amounts.reduce((sum, a) => sum + a, 0),
    silent:
      firstSilent === undefined
        ? undefined
        : {
            years: [firstSilent, ...laterSilent],
            collected: silentYears.reduce((sum, y) => sum + y.collected, 0),
            notices: silentYears.reduce((sum, y) => sum + (y.notices ?? 0), 0),
            website:
              firstWebsite === undefined || sentence === undefined
                ? undefined
                : { years: [firstWebsite, ...laterWebsite], sentence },
          },
  };
});
