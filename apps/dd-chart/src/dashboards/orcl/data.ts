import type { TypeMap } from "apache-arrow";
import { query, type Row } from "../../access";
import { palette, type CssColor } from "../../palette";
import { OTHERS } from "./neutral";

// What every section shares: where the tables are, how to read them, how time is counted, and the
// few facts about the register that more than one chart must state the same way. Counts are of the
// crawl of 2026-12-21; docs/knowledge-base/orcl/rcl/ says where each comes from.

/** The cleaned schema, the only one this dashboard reads. */
export const RCL = "lake.data.orcl.rcl";

/** Its thirteen tables: `from ${TABLE.returns}`. */
export const TABLE = {
  /** Who lobbied for whom: a client name on a return. 31,275 rows; start here. */
  return_clients: `${RCL}.return_clients`,
  /** A return: one firm, one quarter, with clients, nil or blank. 6,599 rows. */
  returns: `${RCL}.returns`,
  /** A register entry: status, dates, company number, code of conduct. 352 rows. */
  registrants: `${RCL}.registrants`,
  /** The directors or partners a firm lists now, not its lobbyists. 7,344 rows. */
  officers: `${RCL}.officers`,
  /** A client record. 6,237 rows. */
  clients: `${RCL}.clients`,
  /** The firms a client's own page names, by quarter: the same declarations as return_clients. */
  client_page_registrants: `${RCL}.client_page_registrants`,
  /** What the bulk files of 2023 Q1 on said, lost firms included: the same declarations again. */
  quarterly_file_clients: `${RCL}.quarterly_file_clients`,
  /** Who was on the register in each yearly file, under its name then. 963 rows. */
  register_editions: `${RCL}.register_editions`,
  /** Which bulk files exist. 56 rows. */
  bulk_files: `${RCL}.bulk_files`,
  /** The official count of registrants, notices, penalties, fees and costs, a row a financial year. 12 rows. */
  accounts_years: `${RCL}.accounts_years`,
  /** The penalties that name a firm. 16 rows. */
  civil_penalties: `${RCL}.civil_penalties`,
  /** The statements of accounts. 18 rows. */
  accounts_documents: `${RCL}.accounts_documents`,
  /** Their text by page. 418 rows. */
  accounts_pages: `${RCL}.accounts_pages`,
} as const;
export type Table = keyof typeof TABLE;

/**
 * Runs `sql` on the lake and gives its rows, typed by the Arrow types the caller states; `what` says
 * what was read, for the error when there is none. Every table is one small file (the largest,
 * return_clients, is 0.4 MB and reads whole in a third of a second), so aggregate in SQL or in the
 * browser, whichever is plainer. A table outside the cleaned schema is refused.
 *
 * The row types leave null out, though a SQL NULL does arrive as null: select none, by a coalesce
 * in SQL (see `NO_DAY`). An integer wider than 32 bits (count(*), sum, BIGINT) arrives as a bigint:
 * cast it `::int` or `::double`.
 */
export async function read<T extends TypeMap>(sql: string, what: string): Promise<Row<T>[]> {
  const rows = await readAny<T>(sql);
  if (rows.length === 0) throw new Error(`No ${what} in ${RCL}`);
  return rows;
}
/** The same for a query that may rightly find nothing, such as a search for a name. */
export async function readAny<T extends TypeMap>(sql: string): Promise<Row<T>[]> {
  const stray = sql.match(/\blake\.[\w.]+/g)?.find((name) => !name.startsWith(`${RCL}.`));
  if (stray !== undefined) throw new Error(`${stray} is outside ${RCL}`);
  return query<T>(sql);
}
/** `text` as a SQL string literal, for a value a reader typed or a name with a quote in it. */
export const sqlText = (text: string): string => `'${text.replaceAll("'", "''")}'`;

// Time. No Date crosses from SQL: a DATE column is selected as a count (an Int32), which sorts,
// subtracts and is a ready x value. format.ts turns each count into words.

/** SQL for a DATE column as whole days since 1970-01-01, an Int32: `${daySql("registered_since")} as registered`. */
export const daySql = (column: string): string =>
  `datediff('day', DATE '1970-01-01', ${column})::int`;
/**
 * The day a nullable DATE column takes when null (`coalesce(${daySql("ceased_on")}, ${NO_DAY})`):
 * a loader turns it into `undefined` with `dayOrNone`, so no null leaves SQL.
 */
export const NO_DAY = -2_147_483_648;
export const dayOrNone = (day: number): number | undefined => (day === NO_DAY ? undefined : day);
/** A day as a Date at midnight UTC, for a time scale; read it with the getUTC methods. */
export const toDate = (day: number): Date => new Date(day * 86_400_000);
/** The day of a calendar date, months from 1: `dayOf(2025, 2, 13)`. */
export const dayOf = (year: number, month: number, date: number): number =>
  Date.UTC(year, month - 1, date) / 86_400_000;

/**
 * SQL for the quarter of a DATE column, as year × 4 + quarter − 1 (an Int32), so quarters subtract
 * and a missing one leaves a gap: `${quarterSql()} as quarter` reads `quarter_start`.
 */
export const quarterSql = (column = "quarter_start"): string =>
  `(year(${column}) * 4 + quarter(${column}) - 1)::int`;
/** The quarter of a year and its quarter 1 to 4: `quarterOf(2024, 3)` is 8098. */
export const quarterOf = (year: number, quarter: 1 | 2 | 3 | 4): number => year * 4 + quarter - 1;
/** The calendar year a quarter is in, and which of its four it is. */
export const quarterYear = (quarter: number): number => Math.floor(quarter / 4);
export const quarterNumber = (quarter: number): number => (quarter % 4) + 1;
/** The first day of a quarter. */
export const quarterStart = (quarter: number): number =>
  dayOf(quarterYear(quarter), (quarter % 4) * 3 + 1, 1);
/** A quarter as SQL: `where quarter_start = ${quarterDate(q)}`. */
export const quarterDate = (quarter: number): string =>
  `DATE '${String(quarterYear(quarter))}-${String((quarter % 4) * 3 + 1).padStart(2, "0")}-01'`;

/**
 * The financial year, April to March, that a quarter or a day falls in, as the calendar year it
 * ends in: `accounts_years` has one row for each, `year(year_end)`. 2024 Q1 is in 2024, Q2 in 2025.
 */
export const financialYearOfQuarter = (quarter: number): number =>
  quarterYear(quarter) + (quarter % 4 === 0 ? 0 : 1);
export const financialYearOfDay = (day: number): number =>
  toDate(day).getUTCFullYear() + (toDate(day).getUTCMonth() < 3 ? 0 : 1);
/** The financial years of the statements of accounts: 2014-15, with 41 registrants at its end, to 2025-26. */
export const FIRST_FINANCIAL_YEAR = 2015;
export const LAST_FINANCIAL_YEAR = 2026;

/**
 * The first quarter with returns. The duty to register began on 1 April 2015, so 2015 Q1 is no full
 * quarter: it holds the "three months before applying" of the first firms.
 */
export const FIRST_QUARTER = quarterOf(2015, 1);
/** The last quarter the crawl of 2026-12-21 holds. A chart that must follow the lake reads its own max. */
export const LAST_QUARTER = quarterOf(2026, 3);
/**
 * April to June 2023 is on no profile and no client page: a gap in publication, not a quarter of
 * silence. A series over time shows it as a gap, and clients gained or lost are never read across it.
 */
export const MISSING_QUARTER = quarterOf(2023, 2);
/** Every quarter from the first to the last, the missing one among them: an x domain with the gap in it. */
export const QUARTERS: readonly number[] = Array.from(
  { length: LAST_QUARTER - FIRST_QUARTER + 1 },
  (_, i) => FIRST_QUARTER + i,
);

/**
 * No profile ceased before 13 February 2025, so firms that left earlier are missing with all their
 * returns: 69 firms on profiles at 31 March 2016 against an official 116. Counts over time from the
 * returns are too low before it; the size of the register is `accounts_years.registrants`.
 */
export const EARLIEST_CEASED = dayOf(2025, 2, 13);

/**
 * The firm that bends the totals. Policy Connect runs the secretariats of parliamentary groups; from
 * 2017 Q3 it names each paying member as a client, 90 to 247 a quarter: 46.9% of all client rows in
 * 2018. A chart of client rows over time leaves it out or shows it apart; a count of firms is safe.
 */
export const POLICY_CONNECT = {
  id: "0012400001C5GWuAAN",
  name: "Policy Connect Limited",
  /** Its first quarter of hundreds of clients. */
  from: quarterOf(2017, 3),
} as const;
/** SQL true for every firm but Policy Connect, on a table with `registrant_id`. */
export const NOT_POLICY_CONNECT = `registrant_id <> '${POLICY_CONNECT.id}'`;

/** The Registrar's test row, an entry only the bulk files name: never a firm. */
export const TEST_ENTRY = "files:Test CMS";

/**
 * SQL true for every return but three of 2015 Q4 that look misdated: their first list holds clients
 * of 2020-21 (Terrapin, Luther Pendragon, Sovereign Strategy). For a list of 2015 Q4 and for any
 * "first quarter of a client", on `returns` or `return_clients`.
 */
export const NOT_MISDATED = `not (quarter_start = DATE '2015-10-01' and return_no = 1 and registrant_id in ('00124000008z1rzAAA', '00124000006QOP7AAO', '00124000006R6BLAA0'))`;

/**
 * `returns.outcome`: what a firm's return for a quarter says, with one colour each wherever a chart
 * tells them apart. Nil is a declaration that no lobbying met the definition; blank is a page that
 * says nothing, 12 returns in all, so it is grey. No row at all is a fourth thing: late, unpaid, not
 * registered then or lost.
 */
export const OUTCOMES = {
  clients: { label: "Named clients", colour: palette.categorical[0] },
  nil: { label: "Nil return", colour: palette.categorical[1] },
  blank: { label: "Blank", colour: OTHERS },
} as const satisfies Readonly<Record<string, { label: string; colour: CssColor }>>;
export type Outcome = keyof typeof OUTCOMES;
export const isOutcome = (value: string): value is Outcome => value in OUTCOMES;

/**
 * `registrants.status`. Today's register is `status = 'current'` (256), not `ceased_on is null`:
 * the 36 entries that only a bulk file names have no date either.
 */
export const STATUSES = {
  current: "On the register",
  ceased: "Ceased",
  no_profile: "Only in the bulk files",
} as const;
export type Status = keyof typeof STATUSES;
export const isStatus = (value: string): value is Status => value in STATUSES;
