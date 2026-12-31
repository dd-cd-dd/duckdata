import type { Bool, Int32, TypeMap, Utf8 } from "apache-arrow";
import { query, type Row } from "../../access";
import { ink, palette, type CssColor } from "../../palette";
import { firmShort } from "./format";

// What every section shares: reading the tables, counting time, what each colour means, and the
// facts more than one chart must state the same way. docs/knowledge-base/orcl/rcl/ has the tables.

/** The cleaned schema: `from ${RCL}.returns`. */
export const RCL = "lake.data.orcl.rcl";

/**
 * Runs `sql` on the lake and gives its rows; `what` says what was read, for the error when there is
 * none. The row types leave null out, so coalesce it in SQL; cast count(*) and sum `::int`, as a
 * wider integer arrives as a bigint.
 */
export async function read<T extends TypeMap>(sql: string, what: string): Promise<Row<T>[]> {
  const rows = await query<T>(sql);
  if (rows.length === 0) throw new Error(`No ${what} in ${RCL}`);
  return rows;
}
/** `text` as a SQL string literal. */
export const sqlText = (text: string): string => `'${text.replaceAll("'", "''")}'`;
/** `load` run once for the page, however many sections ask; a failure is not kept. */
export const once = <T>(load: () => Promise<T>): (() => Promise<T>) => {
  let held: Promise<T> | undefined;
  return () =>
    (held ??= load().catch((error: unknown) => {
      held = undefined;
      throw error;
    }));
};
/** Map.groupBy, which the ES2023 target lacks. */
export const groupBy = <T, K>(items: readonly T[], key: (item: T) => K): Map<K, T[]> => {
  const groups = new Map<K, T[]>();
  for (const item of items) {
    const group = groups.get(key(item));
    if (group === undefined) groups.set(key(item), [item]);
    else group.push(item);
  }
  return groups;
};

// Time. A day is whole days since 1970-01-01 and a quarter is year × 4 + quarter − 1, so both
// subtract and a missing quarter leaves a gap. format.ts turns each into words.

/** SQL for a DATE column as a day. */
export const daySql = (column: string): string =>
  `datediff('day', DATE '1970-01-01', ${column})::int`;
/** A day as a Date at midnight UTC: read it with the getUTC methods. */
export const toDate = (day: number): Date => new Date(day * 86_400_000);
/** The day of a calendar date, months from 1. */
export const dayOf = (year: number, month: number, date: number): number =>
  Date.UTC(year, month - 1, date) / 86_400_000;
/** The financial year, April to March, that a day falls in, as the calendar year it ends in: 1 April is 275 days before 1 January. */
export const financialYearOfDay = (day: number): number => toDate(day + 275).getUTCFullYear();

/** SQL for the quarter of a DATE column. */
export const quarterSql = (column = "quarter_start"): string =>
  `(year(${column}) * 4 + quarter(${column}) - 1)::int`;
const quarterOf = (year: number, quarter: 1 | 2 | 3 | 4): number => year * 4 + quarter - 1;
export const quarterYear = (quarter: number): number => Math.floor(quarter / 4);
/** Which of its year's four a quarter is, 1 to 4. */
export const quarterNumber = (quarter: number): number => (quarter % 4) + 1;
/** The first day of a quarter. */
export const quarterStart = (quarter: number): number =>
  dayOf(quarterYear(quarter), (quarter % 4) * 3 + 1, 1);
/** A quarter as SQL: `where quarter_start = ${quarterDate(q)}`. */
export const quarterDate = (quarter: number): string =>
  `DATE '${toDate(quarterStart(quarter)).toISOString().slice(0, 10)}'`;

/** The first quarter with returns: the "three months before applying" of the first firms, as the duty began on 1 April 2015. */
export const FIRST_QUARTER = quarterOf(2015, 1);
/** The quarter on no firm's page: a gap in publication, not silence, so nothing is read across it. */
export const MISSING_QUARTER = quarterOf(2023, 2);
export const MISSING_QUARTER_LABEL = "2023 Q2: not published";

/** The survivorship caveat in one clause; chart 1 tells it in full. */
export const SURVIVORSHIP_POINTER = "firms that left before February 2025 are missing (chart 1)";

/**
 * The firm that bends the totals: it runs the secretariats of parliamentary groups and from 2017 Q3
 * names each paying member as a client. A chart of client names over time sets it apart.
 */
export const POLICY_CONNECT = {
  id: "0012400001C5GWuAAN",
  name: "Policy Connect Limited",
  /** Its first quarter of hundreds of clients. */
  from: quarterOf(2017, 3),
} as const;

/** The Registrar's test row, an entry only the bulk files name: never a firm. */
export const TEST_ENTRY = "files:Test CMS";

/** SQL true for every return but three of 2015 Q4 whose lists hold clients of 2020-21, on `returns` or `return_clients`. */
export const NOT_MISDATED = `not (quarter_start = DATE '2015-10-01' and return_no = 1 and registrant_id in ('00124000008z1rzAAA', '00124000006QOP7AAO', '00124000006R6BLAA0'))`;

/** The page's colours, each with one meaning on all ten charts; no chart picks its own. */
export const COLOUR = {
  /** What the returns name: clients, declarations, firms, a named penalty. */
  named: palette.categorical[0],
  /** A nil return, or a firm whose returns in the period shown are all nil. */
  nil: palette.categorical[1],
  /** Policy Connect. The palette's third colour, pink, is too close to the figure background. */
  policyConnect: palette.categorical[3],
  /** Everything that is not the subject. Unlike `ink`, it keeps its value in a white tooltip; text on it is `ink.primary`. */
  context: "color-mix(in srgb, var(--palette-ink) 36%, var(--figure-background))",
  /** What is not a series from the returns, or sums one up: the Registrar's count, medians, limits. */
  reference: ink.primary,
} as const satisfies Readonly<Record<string, CssColor>>;
/** The one light fill behind marks of `colour`. */
export const tint = (colour: CssColor): CssColor =>
  `color-mix(in srgb, ${colour} 30%, var(--figure-background))`;

/** `returns.outcome`: nil declares that no lobbying met the definition, blank says nothing. */
export const OUTCOMES = {
  clients: { label: "Named clients", colour: COLOUR.named },
  nil: { label: "Nil return", colour: COLOUR.nil },
  blank: { label: "Blank", colour: COLOUR.context },
} as const satisfies Readonly<Record<string, { label: string; colour: CssColor }>>;
export type Outcome = keyof typeof OUTCOMES;
const isOutcome = (value: string): value is Outcome => value in OUTCOMES;

/** The page's only ordered colours: for how many quarters, `from` or more, a firm has named a client name. */
export const TENURE = [
  { label: "First time", from: 1, colour: palette.sequential.continuous(0.45) },
  { label: "2 to 8 quarters", from: 2, colour: palette.sequential.continuous(0.85) },
  { label: "9 or more", from: 9, colour: palette.sequential.continuous(1.25) },
] as const satisfies readonly { label: string; from: number; colour: CssColor }[];
export const tenureOf = (quarters: number): (typeof TENURE)[number] =>
  TENURE.findLast((bin) => quarters >= bin.from) ?? TENURE[0];

/** The ticks of every log axis of counts, up to `max`; zero goes in a ZeroBand beside it. */
export const logTicks = (max: number): readonly number[] =>
  [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].filter((t) => t <= max);

/** A fact typed in by hand: the day it was typed and where it is from. `typedIn` of format.ts says so. */
export interface TypedIn {
  readonly typedOn: number;
  readonly from: string;
}
/** The UK general elections since the register began, each with the quarter most of its campaign fell in. */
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
/** The most a civil penalty can be. */
export const MAX_PENALTY_GBP = {
  typedOn: dayOf(2026, 12, 30),
  from: "section 16 of the Transparency of Lobbying, Non-Party Campaigning and Trade Union Administration Act 2014",
  pounds: 7_500,
} as const satisfies TypedIn & { readonly pounds: number };

/**
 * SQL for a client name with its spelling folded: lower case, no accents or apostrophes, '&' as
 * 'and', and each run of other punctuation, legal forms and "the" as one space. It joins "Pfizer"
 * and "Pfizer Ltd.", not a renamed client or a parent and its subsidiary.
 */
export const foldedNameSql = (column: string): string =>
  `trim(regexp_replace(replace(translate(lower(strip_accents(${column})), 'ø’''', 'o'), '&', ' and '), '([^\\p{L}\\p{N}]|\\b(limited|ltd|plc|llp|lp|inc|incorporated|corporation|corp|company|the)\\b)+', ' ', 'g'))`;

/** A firm of the register, as its own page shows it today. */
export interface Firm {
  readonly id: string;
  /** Today's name, also on its old returns. */
  readonly name: string;
  /** The one short name it has in every label. */
  readonly short: string;
  /** Named only by a bulk file: no page, no dates and no returns. */
  readonly fileOnly: boolean;
  /** Company, Partnership, Individual or Other as declared; "" where only a bulk file names it. */
  readonly type: string;
  /** The day it registered and the day it ceased, where its page gives one. */
  readonly registered: number | undefined;
  readonly ceased: number | undefined;
  /** The day its page was read. */
  readonly readOn: number;
  /** Whether it had ceased by then: a ceasing day can lie ahead. */
  readonly left: boolean;
}
/** The day a null date leaves SQL as. */
const NO_DAY = -2_147_483_648;
/** Every firm by `registrant_id`, in order of name. */
export const loadFirms = once(async (): Promise<ReadonlyMap<string, Firm>> => {
  const rows = await read<{
    id: Utf8;
    name: Utf8;
    fileOnly: Bool;
    type: Utf8;
    registered: Int32;
    ceased: Int32;
    readOn: Int32;
  }>(
    `select registrant_id as id, registrant_name as name, status = 'no_profile' as "fileOnly",
  coalesce(registrant_type, '') as type,
  coalesce(${daySql("registered_since")}, ${String(NO_DAY)}) as registered,
  coalesce(${daySql("ceased_on")}, ${String(NO_DAY)}) as ceased,
  ${daySql("dd_as_at_date::date")} as "readOn"
from ${RCL}.registrants
order by name, id`,
    "firms",
  );
  return new Map(
    rows.map((row): [string, Firm] => [
      row.id,
      {
        ...row,
        short: firmShort(row.name),
        registered: row.registered === NO_DAY ? undefined : row.registered,
        ceased: row.ceased === NO_DAY ? undefined : row.ceased,
        left: row.ceased !== NO_DAY && row.ceased <= row.readOn,
      },
    ]),
  );
});
/** The day the register was read: the newest of its firms' pages. */
export const readDay = (firms: ReadonlyMap<string, Firm>): number =>
  Math.max(...[...firms.values()].map((firm) => firm.readOn));

/** One return: what one firm's page says for one quarter. A firm can show a quarter twice. */
export interface Return {
  /** The firm's `registrant_id`: a key of `loadFirms`. */
  readonly firm: string;
  readonly quarter: number;
  readonly outcome: Outcome;
  /** The declarations on it: 0 unless the outcome is clients. */
  readonly clients: number;
}
/** Every return, ordered by firm, quarter and number, the three misdated ones among them. */
export const loadReturns = once(async (): Promise<readonly Return[]> => {
  const rows = await read<{ firm: Utf8; quarter: Int32; outcome: Utf8; clients: Int32 }>(
    `select registrant_id as firm, ${quarterSql()} as quarter, outcome, clients_named::int as clients
from ${RCL}.returns
order by firm, quarter, return_no`,
    "returns",
  );
  return rows.map(({ outcome, ...row }): Return => {
    if (!isOutcome(outcome)) throw new Error(`Unknown outcome ${outcome}`);
    return { ...row, outcome };
  });
});
/** The newest quarter with a return. */
export const lastQuarter = (returns: readonly Return[]): number =>
  Math.max(...returns.map((r) => r.quarter));
