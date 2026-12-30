import type { Bool, Int32, Utf8 } from "apache-arrow";
import { TABLE, TEST_ENTRY, daySql, quarterSql, read, readAny, sqlText } from "../data";

/**
 * A register file made within a month before a 31 March: who was on the register then, by name,
 * whether or not a profile is left. The only check on the profiles' count that names firms.
 */
export interface RegisterFile {
  /** The day its newest record was made: the file is of that day or a little later. */
  readonly newest: number;
  /** The firms it names. */
  readonly names: number;
  /** Those of them that have no profile now. */
  readonly withoutProfile: number;
  /** Profiles this chart counts at the 31 March that the file does not name. */
  readonly countedNotNamed: number;
}

/** The register at one 31 March: the Registrar's count, and what the profiles can still show of it. */
export interface Year {
  /** The calendar year the financial year ends in: 2016 is 2015-16. */
  readonly year: number;
  /** Its 31 March, the day both counts are of, as days since 1970-01-01. */
  readonly day: number;
  /** Registrants, as the statement of accounts gives them. */
  readonly official: number;
  /** Profiles published today that, by their own dates, were registered by that day and had not ceased. */
  readonly profiles: number;
  /**
   * Official less profiles. A difference of two counts, not a count of firms: a profile that left
   * and rejoined can keep its first date and be counted while it was away. Below zero from 2025.
   */
  readonly missing: number;
  /** The official count less that of the 31 March before; the first year has none before it. */
  readonly change: number | undefined;
  /** The financial year of the statement the official count is read from: "2017-18". */
  readonly statedIn: string;
  /** False where the year's own statement is not on GOV.UK and a later one gives its count. */
  readonly ownStatement: boolean;
  /** Profiles not counted whose record was made by that day, their registration date being later. */
  readonly datedLater: number;
  /** The register file of that month, where the lake holds one. */
  readonly file: RegisterFile | undefined;
}

export interface Register {
  /** Every financial year with a statement, oldest first. */
  readonly years: readonly [Year, ...Year[]];
  /** The year the profiles fall furthest short of the count. */
  readonly widest: Year;
  /** The last year they fall short, if it is another. */
  readonly lastShort: Year | undefined;
  /** The earliest ceasing day on any profile: firms that left for good before it have none. */
  readonly earliestCeased: number;
  /** The profiles that carry a ceasing day. */
  readonly ceased: number;
  /** Firms that only a bulk file names: they have no profile, so no dates and no returns. */
  readonly lost: number;
  /** The first quarter the bulk files hold, as year × 4 + quarter − 1: nothing names a lost firm before it. */
  readonly filesFrom: number;
}

/** True of a profile `g` that its own dates put on the register on the day `day` (SQL). */
const onRegister = (g: string, day: string): string =>
  `${g}.status <> 'no_profile' and ${g}.registered_since <= ${day}
     and (${g}.ceased_on is null or ${g}.ceased_on > ${day})`;

/**
 * The official head count of each 31 March beside the profiles on the register that day, the
 * register files that can check the profiles by name, and the day from which the profiles keep the
 * firms that leave.
 */
export async function loadRegister(): Promise<Register> {
  const [rows, files, [kept]] = await Promise.all([
    read<{
      year: Int32;
      day: Int32;
      official: Int32;
      profiles: Int32;
      dated_later: Int32;
      stated_in: Utf8;
      own_statement: Bool;
    }>(
      `select year(a.year_end)::int as year, ${daySql("a.year_end")} as day,
  a.registrants::int as official,
  (select count(*) from ${TABLE.registrants} as g
   where ${onRegister("g", "a.year_end")})::int as profiles,
  (select count(*) from ${TABLE.registrants} as g
   where g.status <> 'no_profile' and g.registered_since > a.year_end
     and exists (select 1 from ${TABLE.register_editions} as e
                 where e.registrant_id = g.registrant_id
                   and e.record_created_at::date <= a.year_end))::int as dated_later,
  a.stated_in, a.stated_in = a.financial_year as own_statement
from ${TABLE.accounts_years} as a
order by a.year_end`,
      "statements of accounts",
    ),
    readAny<{
      year: Int32;
      newest: Int32;
      names: Int32;
      without_profile: Int32;
      counted_not_named: Int32;
    }>(
      `with file as (
  select edition, count(*)::int as names, max(record_created_at)::date as newest
  from ${TABLE.register_editions} group by edition
)
select year(a.year_end)::int as year, ${daySql("f.newest")} as newest, f.names,
  (select count(*) from ${TABLE.register_editions} as e
   join ${TABLE.registrants} as g using (registrant_id)
   where e.edition = f.edition and g.status = 'no_profile')::int as without_profile,
  (select count(*) from ${TABLE.registrants} as g
   where ${onRegister("g", "a.year_end")}
     and not exists (select 1 from ${TABLE.register_editions} as e
                     where e.edition = f.edition
                       and e.registrant_id = g.registrant_id))::int as counted_not_named
from file as f
join ${TABLE.accounts_years} as a on datediff('day', f.newest, a.year_end) between 0 and 31
order by a.year_end`,
    ),
    read<{ earliest: Int32; ceased: Int32; lost: Int32; files_from: Int32 }>(
      `select ${daySql("min(g.ceased_on)")} as earliest, count(g.ceased_on)::int as ceased,
  count(*) filter (where g.status = 'no_profile'
    and g.registrant_id <> ${sqlText(TEST_ENTRY)})::int as lost,
  ${quarterSql("min(f.first)")} as files_from
from ${TABLE.registrants} as g
cross join (select min(quarter_start) as first from ${TABLE.quarterly_file_clients}) as f
having count(g.ceased_on) > 0 and min(f.first) is not null`,
      "ceased profiles",
    ),
  ]);
  const years = rows.map((r, i): Year => {
    const before = rows[i - 1];
    const file = files.find((f) => f.year === r.year);
    return {
      year: r.year,
      day: r.day,
      official: r.official,
      profiles: r.profiles,
      missing: r.official - r.profiles,
      change: before === undefined ? undefined : r.official - before.official,
      statedIn: r.stated_in,
      ownStatement: r.own_statement,
      datedLater: r.dated_later,
      file: file && {
        newest: file.newest,
        names: file.names,
        withoutProfile: file.without_profile,
        countedNotNamed: file.counted_not_named,
      },
    };
  });
  const [first, ...rest] = years;
  if (first === undefined || kept === undefined) throw new Error("No statements of accounts");
  const widest = years.reduce((a, b) => (b.missing > a.missing ? b : a), first);
  return {
    years: [first, ...rest],
    widest,
    lastShort: years.findLast((y) => y.missing > 0 && y !== widest),
    earliestCeased: kept.earliest,
    ceased: kept.ceased,
    lost: kept.lost,
    filesFrom: kept.files_from,
  };
}
