import type { Int32, TypeMap, Utf8 } from "apache-arrow";
import { query, type Row } from "../../access";
import { ink, palette, type CssColor } from "../../palette";
import { firmShort } from "./format";
import { OTHERS } from "./neutral";

// What every section shares: where the tables are, how to read them, how time is counted, what each
// colour means, and the few facts about the register that more than one chart must state the same
// way. Counts are of the data as read on 21 Dec 2026; docs/knowledge-base/orcl/rcl/ says where each
// comes from.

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
/**
 * `load` run at most once for the page, however many sections ask and however often one is shown
 * again: `export const loadThing = once(async () => ...)`. A failure is not kept, so the next call
 * reads again.
 */
export const once = <T>(load: () => Promise<T>): (() => Promise<T>) => {
  let held: Promise<T> | undefined;
  return () =>
    (held ??= load().catch((error: unknown) => {
      held = undefined;
      throw error;
    }));
};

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
 * The financial year, April to March, that a day falls in, as the calendar year it ends in:
 * `accounts_years` has one row for each, `year(year_end)`, from 2014-15 to 2025-26.
 */
export const financialYearOfDay = (day: number): number =>
  toDate(day).getUTCFullYear() + (toDate(day).getUTCMonth() < 3 ? 0 : 1);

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
/** What MissingQuarter.svelte writes on its hatch, for a tooltip or a table cell to say the same. */
export const MISSING_QUARTER_LABEL = "2023 Q2: not published";
/** The last four quarters, 2025 Q4 to 2026 Q3: "the last four returns" of a firm. */
export const LATEST_FOUR = [
  LAST_QUARTER - 3,
  LAST_QUARTER - 2,
  LAST_QUARTER - 1,
  LAST_QUARTER,
] as const;
/** SQL true for a row of those four quarters, on a table with `quarter_start`. */
export const IN_LATEST_FOUR = `quarter_start between ${quarterDate(LAST_QUARTER - 3)} and ${quarterDate(LAST_QUARTER)}`;

/** The day the register was read: 21 Dec 2026. Everything on the page is as it stood then. */
export const CRAWL_DAY = dayOf(2026, 12, 21);
/**
 * Whether a firm has left the register: it has a ceasing day on or before the day the register was
 * read. The one firm whose ceasing day is 1 Jan 2027 counts as still registered everywhere.
 */
export const hasLeft = (ceasedOn: number | undefined): boolean =>
  ceasedOn !== undefined && ceasedOn <= CRAWL_DAY;
/**
 * The one clause every chart but the first gives the survivorship caveat in, inside its note. The
 * header and chart 1 tell it in full: no firm has a ceasing day before 13 February 2025, so firms
 * that left earlier are missing with all their returns, and counts over time from the returns are
 * too low before it; the size of the register is `accounts_years.registrants`.
 */
export const SURVIVORSHIP_POINTER = "firms that left before February 2025 are missing (chart 1)";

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
/**
 * How a deck says what it did with Policy Connect. A chart that counts client names says one of
 * these, unless Policy Connect is drawn and labelled on it.
 */
export const POLICY_CONNECT_DECK = {
  included: "Policy Connect included",
  leftOut: "Policy Connect left out",
  apart: "Policy Connect apart",
} as const;

/** The Registrar's test row, an entry only the bulk files name: never a firm. */
export const TEST_ENTRY = "files:Test CMS";

/**
 * SQL true for every return but three of 2015 Q4 that look misdated: their first list holds clients
 * of 2020-21 (Terrapin, Luther Pendragon, Sovereign Strategy). For a list of 2015 Q4 and for any
 * "first quarter of a client", on `returns` or `return_clients`.
 */
export const NOT_MISDATED = `not (quarter_start = DATE '2015-10-01' and return_no = 1 and registrant_id in ('00124000008z1rzAAA', '00124000006QOP7AAO', '00124000006R6BLAA0'))`;

/**
 * The page's colours, each with one meaning on all ten charts. No chart picks its own, and no other
 * hue appears: text on a fill takes `labelInk(fill)`; axes, gridlines, leaders and outlines take
 * `ink.axis`, `ink.hairline` and `ink.secondary`; an empty cell is the figure background.
 */
export const COLOUR = {
  /**
   * Blue. The subject as the data holds it: a return that names clients, any count of client names
   * or declarations, the firms the data shows, a named penalty, a government's dots.
   */
  named: palette.categorical[0],
  /** Orange. A nil return, or a firm whose returns in the period shown are all nil. Nothing else. */
  nil: palette.categorical[1],
  /**
   * Coral. Policy Connect, wherever it is drawn, and nothing else. The palette's third colour, pink,
   * is skipped: it is too close to the figure background.
   */
  policyConnect: palette.categorical[3],
  /**
   * Grey. Everything that is not the subject: other quarters, blank returns, the other two client
   * tables, pounds collected. No "#rrggbb", so text on it is `ink.primary`, not `labelInk`.
   */
  context: OTHERS,
  /**
   * The figure's ink, which follows dark mode. Only marks that are not a series from the returns or
   * that summarise one: the Registrar's count, the £7,500 maximum, election days, medians, quartile
   * bars, seasonal ranges. No data series is drawn in it beside the palette's colours.
   */
  reference: ink.primary,
} as const satisfies Readonly<Record<string, CssColor>>;
/**
 * The one light fill behind marks of `colour`: a violin's shape under its dots, the gap between two
 * lines. A third of the colour in the figure background, so it is no ordered shade (see `TENURE`).
 */
export const tint = (colour: CssColor): CssColor =>
  `color-mix(in srgb, ${colour} 30%, var(--figure-background))`;

/**
 * `returns.outcome`: what a firm's return for a quarter says. Nil is a declaration that no lobbying
 * met the definition; blank is a page that says nothing, 12 returns in all, so it is grey. No return
 * at all is a fourth thing, drawn as the figure background: late, not registered then or lost.
 */
export const OUTCOMES = {
  clients: { label: "Named clients", colour: COLOUR.named },
  nil: { label: "Nil return", colour: COLOUR.nil },
  blank: { label: "Blank", colour: COLOUR.context },
} as const satisfies Readonly<Record<string, { label: string; colour: CssColor }>>;
export type Outcome = keyof typeof OUTCOMES;
export const isOutcome = (value: string): value is Outcome => value in OUTCOMES;

/**
 * The page's only ordered colours: for how many quarters, up to the one shown, a firm has named the
 * same client name. Three bins of the sequential ramp, dark for longer; `from` is the fewest
 * quarters of each.
 */
export const TENURE = [
  { label: "First time", from: 1, colour: palette.sequential.continuous(0.45) },
  { label: "2 to 8 quarters", from: 2, colour: palette.sequential.continuous(0.85) },
  { label: "9 or more", from: 9, colour: palette.sequential.continuous(1.25) },
] as const satisfies readonly { label: string; from: number; colour: CssColor }[];
/** The bin of a number of quarters named, 1 or more. */
export const tenureOf = (quarters: number): (typeof TENURE)[number] =>
  TENURE.findLast((bin) => quarters >= bin.from) ?? TENURE[0];

/** The two halves of the page, as Frame's eyebrow names them: "About the data · 3", "Notable · 7". */
export const KINDS = { understanding: "About the data", notable: "Notable" } as const;
export type Kind = keyof typeof KINDS;

/**
 * The ticks of every log axis of counts, as far as the axis runs: `logTicks(100)` is 1 to 100.
 * Zero has no place on a log axis; it goes in a ZeroBand beside it.
 */
export const LOG_TICKS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000] as const;
export const logTicks = (max: number): readonly number[] => LOG_TICKS.filter((t) => t <= max);

/**
 * A fact typed in by hand and not read from the data: the day it was typed and where it is from.
 * Each sits in one named constant of this shape, and the tooltip or the table's caption that uses
 * it says so with `typedIn` of format.ts.
 */
export interface TypedIn {
  readonly typedOn: number;
  readonly from: string;
}
/**
 * The polling days of the four UK general elections since the register began, each with the quarter
 * most of its campaign fell in: in 2024 polling day was four days into the quarter after.
 */
export const ELECTIONS = {
  typedOn: dayOf(2026, 12, 30),
  from: "the polling days of the UK general elections of 2015, 2017, 2019 and 2024",
  days: [
    { day: dayOf(2015, 5, 7), campaign: quarterOf(2015, 2) },
    { day: dayOf(2017, 6, 8), campaign: quarterOf(2017, 2) },
    { day: dayOf(2019, 12, 12), campaign: quarterOf(2019, 4) },
    { day: dayOf(2024, 7, 4), campaign: quarterOf(2024, 2) },
  ],
} as const satisfies TypedIn & {
  readonly days: readonly { readonly day: number; readonly campaign: number }[];
};
/** The most a civil penalty can be: `MAX_PENALTY_GBP.pounds`. */
export const MAX_PENALTY_GBP = {
  typedOn: dayOf(2026, 12, 30),
  from: "section 16 of the Transparency of Lobbying, Non-Party Campaigning and Trade Union Administration Act 2014",
  pounds: 7_500,
} as const satisfies TypedIn & { readonly pounds: number };

/** The words `foldedNameSql` drops: legal forms and the article. */
const FOLDED_AWAY = [
  "limited",
  "ltd",
  "plc",
  "llp",
  "lp",
  "inc",
  "incorporated",
  "corporation",
  "corp",
  "company",
  "the",
] as const;
/**
 * SQL for a client name with its spelling folded, the page's one folding (6,776 names become
 * 6,337): lower case, accents stripped (strip_accents leaves 'ø', read as 'o'), '&' read as ' and ',
 * apostrophes dropped, every other run of characters that are not letters or digits read as one
 * space, then the whole words of `FOLDED_AWAY` dropped and the ends trimmed. The words are dropped
 * twice, as two in a row share the space between them. `foldedNameSql("client_name")`; it joins
 * "Pfizer", "Pfizer Ltd." and "Pfizer Limited", not a renamed client or a parent and its subsidiary.
 */
export const foldedNameSql = (column: string): string => {
  const spelled = `regexp_replace(replace(replace(replace(replace(lower(strip_accents(${column})), 'ø', 'o'), '&', ' and '), '’', ''), '''', ''), '[^\\p{L}\\p{N}]+', ' ', 'g')`;
  const away = `' (${FOLDED_AWAY.join("|")}) '`;
  return `trim(regexp_replace(regexp_replace(' ' || ${spelled} || ' ', ${away}, ' ', 'g'), ${away}, ' ', 'g'))`;
};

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

/** A firm of the register, as its own page shows it today. */
export interface Firm {
  readonly id: string;
  /** Today's name, also on its old returns. */
  readonly name: string;
  /** `firmShort(name)`: the one short name it has in every label. */
  readonly short: string;
  readonly status: Status;
  /** Company, Partnership, Individual or Other as declared; "" for 18 firms only a bulk file names. */
  readonly type: string;
  /** The day it registered and the day it ceased, where its page gives one. */
  readonly registered: number | undefined;
  readonly ceased: number | undefined;
  /** `hasLeft(ceased)`. */
  readonly left: boolean;
}
/**
 * Every firm of `registrants` by `registrant_id`, read once for the page: 352, of which 256 are on
 * the register, 60 have a ceasing day and 36 are named by a bulk file only (no dates, no returns).
 */
export const loadFirms: () => Promise<ReadonlyMap<string, Firm>> = once(async () => {
  const rows = await read<{
    id: Utf8;
    name: Utf8;
    status: Utf8;
    type: Utf8;
    registered: Int32;
    ceased: Int32;
  }>(
    `select registrant_id as id, registrant_name as name, status, coalesce(registrant_type, '') as type,
  coalesce(${daySql("registered_since")}, ${String(NO_DAY)}) as registered,
  coalesce(${daySql("ceased_on")}, ${String(NO_DAY)}) as ceased
from ${TABLE.registrants}
order by name, id`,
    "firms",
  );
  return new Map(
    rows.map(({ id, name, status, type, registered, ceased }): [string, Firm] => {
      if (!isStatus(status)) throw new Error(`Unknown status ${status} of ${name}`);
      return [
        id,
        {
          id,
          name,
          short: firmShort(name),
          status,
          type,
          registered: dayOrNone(registered),
          ceased: dayOrNone(ceased),
          left: hasLeft(dayOrNone(ceased)),
        },
      ];
    }),
  );
});

/** One return: what one firm's page says for one quarter. */
export interface Return {
  /** The firm's `registrant_id`: a key of `loadFirms`. */
  readonly firm: string;
  readonly quarter: number;
  /** 1, or 2 where a firm shows a quarter twice (seven returns): part of a return's key. */
  readonly returnNo: number;
  readonly outcome: Outcome;
  /** `clients_named`: the declarations on it, 0 unless the outcome is clients. */
  readonly clients: number;
}
/**
 * Every return, read once for the page: 6,599 from 304 firms, ordered by firm, quarter and number.
 * The three misdated ones of 2015 Q4 are among them (`NOT_MISDATED`).
 */
export const loadReturns: () => Promise<readonly Return[]> = once(async () => {
  const rows = await read<{
    firm: Utf8;
    quarter: Int32;
    returnNo: Int32;
    outcome: Utf8;
    clients: Int32;
  }>(
    `select registrant_id as firm, ${quarterSql()} as quarter, return_no::int as "returnNo", outcome,
  clients_named::int as clients
from ${TABLE.returns}
order by firm, quarter, "returnNo"`,
    "returns",
  );
  return rows.map(({ firm, quarter, returnNo, outcome, clients }): Return => {
    if (!isOutcome(outcome)) throw new Error(`Unknown outcome ${outcome}`);
    return { firm, quarter, returnNo, outcome, clients };
  });
});

/** One declaration: a client name on one firm's return for one quarter. */
export interface Declaration {
  /** The firm's `registrant_id`: a key of `loadFirms`. */
  readonly firm: string;
  readonly quarter: number;
  /** With `firm` and `quarter`, the return it is on. */
  readonly returnNo: number;
  /** `client_name`: the name as typed, with case and spacing folded and nothing else. */
  readonly name: string;
}
/**
 * Every declaration of `return_clients`, read once for the page: 31,275, ordered by firm, quarter,
 * return and name. For a count that is plainer in TypeScript than in SQL; a chart that needs the
 * folded name, the funder's text or one quarter alone writes its own query.
 */
export const loadDeclarations: () => Promise<readonly Declaration[]> = once(async () => {
  const rows = await read<{ firm: Utf8; quarter: Int32; returnNo: Int32; name: Utf8 }>(
    `select registrant_id as firm, ${quarterSql()} as quarter, return_no::int as "returnNo", client_name as name
from ${TABLE.return_clients}
order by firm, quarter, "returnNo", name`,
    "declarations",
  );
  return rows.map(({ firm, quarter, returnNo, name }): Declaration => ({
    firm,
    quarter,
    returnNo,
    name,
  }));
});
