import type { Bool, Int32, Utf8 } from "apache-arrow";
import { NO_DAY, TABLE, daySql, quarterSql, read } from "../data";

/**
 * What the lake has of a source for a quarter or a day: rows; a file that is a fragment of its
 * quarter; a file the Registrar lists that could not be collected; or nothing at all.
 */
export type State = "held" | "fragment" | "unreadable" | "none";
const isState = (value: string): value is State =>
  value === "held" || value === "fragment" || value === "unreadable" || value === "none";

/** What a figure a statement of accounts does not give is read as: no count is negative. */
const NOT_STATED = -1;

/** One calendar quarter in each of the sources that are quarterly. A count of 0 is no row. */
export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** Firms with a return for it on their profile, and the client rows on those returns. */
  readonly firmsFiling: number;
  readonly clientRows: number;
  /** Rows of the clients' own pages that name a firm for it. */
  readonly clientPageRows: number;
  /** The quarter's bulk file, the firms it names and the client rows the lake holds of it. */
  readonly file: State;
  readonly fileFirms: number;
  readonly fileRows: number;
  /**
   * Of those rows, the ones whose firm and client are on the firm's return for this quarter, and
   * for the quarter before: a fragment may hold more of the quarter before than of its own.
   */
  readonly fileOwn: number;
  readonly filePrevious: number;
  /** Profiles whose registration day, and whose ceasing day, falls in it. */
  readonly registered: number;
  readonly ceased: number;
}

/** A file of who was on the register: a yearly one the Registrar lists, or the current register. */
export type RegisterFile =
  | { readonly held: false; readonly name: string; readonly year: number }
  | {
      readonly held: true;
      readonly name: string;
      readonly year: number;
      /** The current register, which the Registrar does not list among the yearly files. */
      readonly current: boolean;
      /** The firms it names. */
      readonly firms: number;
      /** The day its newest record was made: no file is dated, so it is of that day or later. */
      readonly newest: number;
    };

/** One financial year of the statements of accounts. */
export interface Year {
  /** The calendar year it ends in: 2016 is 2015-16. */
  readonly year: number;
  /** Its 31 March, as days since 1970-01-01. */
  readonly end: number;
  /** Registrants that day, and the financial year of the statement that gives the count. */
  readonly registrants: number;
  readonly statedIn: string;
  /** Pages of the statement's text in the lake, and the documents and PDFs listed for the year. */
  readonly pages: number;
  readonly documents: number;
  readonly pdfs: number;
  /** Penalties the statement says were issued in the year, and the pounds collected; if stated. */
  readonly penaltiesIssued: number | undefined;
  readonly penaltiesCollected: number | undefined;
}

/** A day on which penalties that name a firm were issued. */
export interface PenaltyDay {
  readonly day: number;
  readonly firms: readonly string[];
}

export interface Coverage {
  /** Every quarter from the first with a return to the quarter of the crawl. */
  readonly quarters: readonly [Quarter, ...Quarter[]];
  /** Oldest first: the yearly files, then the current register. */
  readonly files: readonly RegisterFile[];
  readonly years: readonly Year[];
  readonly penalties: readonly PenaltyDay[];
  /** The day of the crawl: the one state the undated tables are of. */
  readonly crawled: number;
  readonly officerRows: number;
  readonly clientRecords: number;
  /** Profiles with a registration day, those with a ceasing day, and the first and last such day. */
  readonly profiles: number;
  readonly ceased: number;
  readonly earliestCeased: number;
  readonly latestCeased: number;
}

/**
 * What each of the thirteen tables holds, by quarter or by day: five small reads, one per kind of
 * date a table carries.
 */
export async function loadCoverage(): Promise<Coverage> {
  const [quarterRows, fileRows, yearRows, penaltyRows, [facts]] = await Promise.all([
    read<{
      quarter: Int32;
      firms_filing: Int32;
      client_rows: Int32;
      client_page_rows: Int32;
      file_state: Utf8;
      file_firms: Int32;
      file_rows: Int32;
      file_own: Int32;
      file_previous: Int32;
      registered: Int32;
      ceased: Int32;
    }>(
      `with span as (
  select unnest(generate_series(
    (select min(quarter_start) from ${TABLE.returns}),
    (select date_trunc('quarter', max(dd_effective_date)) from ${TABLE.registrants}),
    interval 3 month))::date as quarter_start
),
ret as (select quarter_start, count(distinct registrant_id) as n from ${TABLE.returns} group by 1),
rc as (select quarter_start, count(*) as n from ${TABLE.return_clients} group by 1),
cp as (select quarter_start, count(*) as n from ${TABLE.client_page_registrants} group by 1),
named as (select distinct registrant_id, client_name, quarter_start from ${TABLE.return_clients}),
qf as (
  select f.quarter_start, bool_or(f.partial_file) as partial, count(*) as n,
    count(own.quarter_start) as own, count(previous.quarter_start) as previous
  from ${TABLE.quarterly_file_clients} as f
  left join named as own on own.registrant_id = f.registrant_id
    and own.client_name = f.client_name and own.quarter_start = f.quarter_start
  left join named as previous on previous.registrant_id = f.registrant_id
    and previous.client_name = f.client_name
    and previous.quarter_start = f.quarter_start - interval 3 month
  group by 1
),
bf as (
  select b.quarter_start, coalesce(b.registrants_in_file, 0) as firms, coalesce(qf.n, 0) as n,
    coalesce(qf.own, 0) as own, coalesce(qf.previous, 0) as previous,
    case when b.rows_held = 0 then 'unreadable' when qf.partial then 'fragment' else 'held' end as state
  from ${TABLE.bulk_files} as b left join qf using (quarter_start)
  where b.contents = 'clients'
),
rg as (
  select date_trunc('quarter', registered_since)::date as quarter_start, count(*) as n
  from ${TABLE.registrants} where registered_since is not null group by 1
),
ce as (
  select date_trunc('quarter', ceased_on)::date as quarter_start, count(*) as n
  from ${TABLE.registrants} where ceased_on is not null group by 1
)
select ${quarterSql("span.quarter_start")} as quarter,
  coalesce(ret.n, 0)::int as firms_filing, coalesce(rc.n, 0)::int as client_rows,
  coalesce(cp.n, 0)::int as client_page_rows, coalesce(bf.state, 'none') as file_state,
  coalesce(bf.firms, 0)::int as file_firms, coalesce(bf.n, 0)::int as file_rows,
  coalesce(bf.own, 0)::int as file_own, coalesce(bf.previous, 0)::int as file_previous,
  coalesce(rg.n, 0)::int as registered, coalesce(ce.n, 0)::int as ceased
from span
left join ret using (quarter_start) left join rc using (quarter_start)
left join cp using (quarter_start) left join bf using (quarter_start)
left join rg using (quarter_start) left join ce using (quarter_start)
order by 1`,
      "quarters",
    ),
    read<{ name: Utf8; year: Int32; held: Bool; current: Bool; firms: Int32; newest: Int32 }>(
      `with edition as (
  select edition, any_value(register_year)::int as year, count(*)::int as firms,
    ${daySql("max(record_created_at)::date")} as newest
  from ${TABLE.register_editions} group by edition
),
listed as (
  select file_name, register_year::int as year from ${TABLE.bulk_files} where contents = 'registrants'
)
select coalesce(e.edition, l.file_name) as name, coalesce(e.year, l.year) as year,
  e.edition is not null as held, l.file_name is null as current, coalesce(e.firms, 0) as firms, coalesce(e.newest, ${String(NO_DAY)}) as newest
from listed as l full join edition as e on e.edition = l.file_name
order by held, year, newest`,
      "register files",
    ),
    read<{
      year: Int32;
      day: Int32;
      registrants: Int32;
      stated_in: Utf8;
      pages: Int32;
      documents: Int32;
      pdfs: Int32;
      penalties_issued: Int32;
      penalties_collected: Int32;
    }>(
      `select year(a.year_end)::int as year, ${daySql("a.year_end")} as day,
  a.registrants::int as registrants, a.stated_in,
  (select count(*) from ${TABLE.accounts_pages} as p
   where p.financial_year = a.financial_year)::int as pages,
  (select count(*) from ${TABLE.accounts_documents} as d
   where d.financial_year = a.financial_year)::int as documents,
  (select count(*) from ${TABLE.accounts_documents} as d
   where d.financial_year = a.financial_year and d.document_format = 'pdf')::int as pdfs,
  coalesce(a.penalties_issued, ${String(NOT_STATED)})::int as penalties_issued,
  coalesce(a.penalties_collected_gbp, ${String(NOT_STATED)})::int as penalties_collected
from ${TABLE.accounts_years} as a
order by a.year_end`,
      "statements of accounts",
    ),
    read<{ day: Int32; firms: Utf8 }>(
      `select ${daySql("issued_on")} as day, string_agg(firm_name, '; ' order by firm_name) as firms
from ${TABLE.civil_penalties} group by issued_on order by issued_on`,
      "named penalties",
    ),
    read<{
      crawled: Int32;
      officer_rows: Int32;
      client_records: Int32;
      profiles: Int32;
      ceased: Int32;
      earliest_ceased: Int32;
      latest_ceased: Int32;
    }>(
      `select ${daySql("max(g.dd_effective_date)")} as crawled,
  (select count(*) from ${TABLE.officers})::int as officer_rows,
  (select count(*) from ${TABLE.clients})::int as client_records,
  count(g.registered_since)::int as profiles, count(g.ceased_on)::int as ceased,
  ${daySql("min(g.ceased_on)")} as earliest_ceased, ${daySql("max(g.ceased_on)")} as latest_ceased
from ${TABLE.registrants} as g
having count(g.ceased_on) > 0`,
      "register entries",
    ),
  ]);
  const quarters = quarterRows.map((r): Quarter => {
    if (!isState(r.file_state)) throw new Error(`Unknown state of a file: ${r.file_state}`);
    return {
      quarter: r.quarter,
      firmsFiling: r.firms_filing,
      clientRows: r.client_rows,
      clientPageRows: r.client_page_rows,
      file: r.file_state,
      fileFirms: r.file_firms,
      fileRows: r.file_rows,
      fileOwn: r.file_own,
      filePrevious: r.file_previous,
      registered: r.registered,
      ceased: r.ceased,
    };
  });
  const [first, ...rest] = quarters;
  if (first === undefined || facts === undefined) throw new Error("No quarters in the register");
  return {
    quarters: [first, ...rest],
    files: fileRows.map((f): RegisterFile =>
      f.held
        ? {
            held: true,
            name: f.name,
            year: f.year,
            current: f.current,
            firms: f.firms,
            newest: f.newest,
          }
        : { held: false, name: f.name, year: f.year },
    ),
    years: yearRows.map((y): Year => ({
      year: y.year,
      end: y.day,
      registrants: y.registrants,
      statedIn: y.stated_in,
      pages: y.pages,
      documents: y.documents,
      pdfs: y.pdfs,
      penaltiesIssued: y.penalties_issued === NOT_STATED ? undefined : y.penalties_issued,
      penaltiesCollected: y.penalties_collected === NOT_STATED ? undefined : y.penalties_collected,
    })),
    penalties: penaltyRows.map((p): PenaltyDay => ({ day: p.day, firms: p.firms.split("; ") })),
    crawled: facts.crawled,
    officerRows: facts.officer_rows,
    clientRecords: facts.client_records,
    profiles: facts.profiles,
    ceased: facts.ceased,
    earliestCeased: facts.earliest_ceased,
    latestCeased: facts.latest_ceased,
  };
}
