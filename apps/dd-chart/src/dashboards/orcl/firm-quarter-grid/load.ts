import type { Int32, Utf8 } from "apache-arrow";
import {
  EARLIEST_CEASED,
  FIRST_QUARTER,
  LAST_QUARTER,
  NOT_MISDATED,
  NO_DAY,
  TABLE,
  dayOrNone,
  daySql,
  isOutcome,
  isStatus,
  quarterOf,
  quarterSql,
  read,
  type Outcome,
  type Status,
} from "../data";
import { formatCount, formatDay, formatQuarter } from "../format";

/** The outcomes in the order the strip stacks them, from the axis up. */
export const STACK: readonly Outcome[] = ["clients", "nil", "blank"];

/** What a firm's return for one quarter says. */
export interface Cell {
  readonly state: Outcome;
  /** The clients it names: the longer list where the register shows the quarter twice. */
  readonly clients: number;
  /** How many times the register lists the quarter for the firm: 1, or 2 for four cells. */
  readonly lists: number;
  /** Lists of the quarter that look misdated and are not counted: 1 for three cells of 2015 Q4. */
  readonly leftOut: number;
}

/** A firm with a return: one row of the grid. */
export interface Firm {
  readonly id: string;
  /** Today's name, on its old returns too. */
  readonly name: string;
  readonly status: Status;
  /** The day the register says it joined, the quarter of that day, and the day it ceased, if it has. */
  readonly registered: number;
  readonly registeredQuarter: number;
  readonly ceased: number | undefined;
  /** The quarters (year × 4 + quarter − 1) of its first and last return. */
  readonly first: number;
  readonly last: number;
  /** Quarters with a return, and how many of those say nil, or name clients. */
  readonly filed: number;
  readonly nil: number;
  readonly withClients: number;
  /** By quarter; a quarter without a return is absent. */
  readonly cells: ReadonlyMap<number, Cell>;
}

/** One quarter: how many firms have a return for it, by what it says. */
export interface Column {
  readonly quarter: number;
  readonly counts: Readonly<Record<Outcome, number>>;
  readonly total: number;
  /** How many of those returns are a firm's first. */
  readonly first: number;
  /** No firm at all has a return for it, between quarters that have: never published. */
  readonly missing: boolean;
}

export interface Grid {
  /** By first return, then last return (latest first), then name. */
  readonly firms: readonly Firm[];
  /** Every quarter from the first with a return to the last, an unpublished one among them. */
  readonly columns: readonly Column[];
  /** The column with the most firms. */
  readonly peak: Column;
  /** The earliest quarter any firm's last return is for, and how many rows end before the last column. */
  readonly earliestEnd: number;
  readonly endEarly: number;
  /** The quarter, after the first, in which the most firms have their first return, and how many of them have ceased since. */
  readonly step: { readonly quarter: number; readonly firms: number; readonly ceased: number };
  /**
   * The leading edge of the staircase: the firms whose first return is for the quarter before they
   * registered, the firms whose first return says nil, and the same of every later return.
   */
  readonly firstBefore: number;
  readonly firstNil: number;
  readonly later: { readonly nil: number; readonly returns: number };
  /** The Registrar's own count of registrants at a 31 March, beside the firms here with a return for that quarter. */
  readonly official: {
    readonly quarter: number;
    readonly registrants: number;
    readonly here: number;
  };
  /** That count for every 31 March the statements of accounts give, by the quarter it ends. */
  readonly officials: ReadonlyMap<number, number>;
}

export type Order = "first" | "nil";

/** The share of a firm's returns that say nil. */
export const nilShare = (firm: Firm): number => firm.nil / firm.filed;

/** The rows as loaded, or by the share of nil returns, all-nil firms first. */
export const ordered = (firms: readonly Firm[], order: Order): readonly Firm[] =>
  order === "first"
    ? firms
    : firms
        .map((firm, at) => ({ firm, at }))
        .toSorted((a, b) => nilShare(b.firm) - nilShare(a.firm) || a.at - b.at)
        .map(({ firm }) => firm);

/** The 31 March whose official count the strip marks: the end of the register's first full year. */
const OFFICIAL = quarterOf(2016, 1);

/**
 * What the section's title and note say in words, typed here once. `loadGrid` refuses a lake that
 * no longer agrees (the next crawl can lose more profiles), so the words cannot go stale beside the
 * chart they sit over.
 */
export const STATED = {
  firms: 304,
  from: FIRST_QUARTER,
  to: LAST_QUARTER,
  /** Quarters with a return, and quarters between them with none. */
  quarters: 46,
  unpublished: 1,
  /** "Late 2024": the earliest quarter a row ends in. */
  earliestEnd: quarterOf(2024, 4),
  /** No profile ceased before it. */
  earliestCeased: EARLIEST_CEASED,
  official: { quarter: OFFICIAL, registrants: 116, here: 69 },
  firstBefore: 179,
  firstNil: 187,
  /** The share of later returns that say nil, in whole percent. */
  laterNil: 29,
} as const;

/**
 * Every return on a profile as one cell a firm and quarter, with the firm's own totals on each row,
 * in the order the grid draws them. Seven firm-quarters are listed twice and make one cell each;
 * the three misdated lists of 2015 Q4 are left out, and their cells say so.
 */
export async function loadGrid(): Promise<Grid> {
  const [rows, counts, leavers] = await Promise.all([
    read<{
      registrant_id: Utf8;
      registrant_name: Utf8;
      status: Utf8;
      registered: Int32;
      registered_quarter: Int32;
      ceased: Int32;
      first_quarter: Int32;
      last_quarter: Int32;
      quarters_filed: Int32;
      nil_quarters: Int32;
      client_quarters: Int32;
      quarter: Int32;
      state: Utf8;
      clients_named: Int32;
      lists: Int32;
      left_out: Int32;
    }>(
      `with cell as (
  select registrant_id, ${quarterSql()} as quarter,
    case when bool_or(outcome = 'clients') then 'clients' when bool_or(outcome = 'nil') then 'nil' else 'blank' end as state,
    max(clients_named)::int as clients_named,
    count(*)::int as lists
  from ${TABLE.returns}
  where ${NOT_MISDATED}
  group by all
), misdated as (
  select registrant_id, ${quarterSql()} as quarter, count(*)::int as lists
  from ${TABLE.returns}
  where not (${NOT_MISDATED})
  group by all
), firm as (
  select registrant_id, min(quarter) as first_quarter, max(quarter) as last_quarter,
    count(*)::int as quarters_filed,
    count(*) filter (where state = 'nil')::int as nil_quarters,
    count(*) filter (where state = 'clients')::int as client_quarters
  from cell
  group by all
)
select g.registrant_id, g.registrant_name, g.status,
  coalesce(${daySql("g.registered_since")}, ${String(NO_DAY)}) as registered,
  coalesce(${quarterSql("g.registered_since")}, 0) as registered_quarter,
  coalesce(${daySql("g.ceased_on")}, ${String(NO_DAY)}) as ceased,
  f.first_quarter, f.last_quarter, f.quarters_filed,
  f.nil_quarters, f.client_quarters, c.quarter, c.state, c.clients_named, c.lists,
  coalesce(m.lists, 0) as left_out
from cell as c
inner join firm as f using (registrant_id)
inner join ${TABLE.registrants} as g using (registrant_id)
left join misdated as m using (registrant_id, quarter)
order by f.first_quarter, f.last_quarter desc, g.registrant_name, g.registrant_id, c.quarter`,
      "returns",
    ),
    read<{ quarter: Int32; registrants: Int32 }>(
      `select ${quarterSql("year_end")} as quarter, registrants::int as registrants
from ${TABLE.accounts_years}
where registrants is not null
order by quarter`,
      "official counts of registrants",
    ),
    read<{ ceased: Int32 }>(
      `select min(${daySql("ceased_on")}) as ceased
from ${TABLE.registrants}
where ceased_on is not null
having count(*) > 0`,
      "profiles that have ceased",
    ),
  ]);

  // Rows arrive firm by firm, so the map keeps the order of the query.
  const byId = new Map<string, Firm & { readonly cells: Map<number, Cell> }>();
  for (const r of rows) {
    if (!isOutcome(r.state)) throw new Error(`Unknown outcome ${r.state}`);
    if (!isStatus(r.status)) throw new Error(`Unknown status ${r.status}`);
    if (r.registered === NO_DAY) throw new Error(`No day of registration for ${r.registrant_name}`);
    const firm = byId.get(r.registrant_id) ?? {
      id: r.registrant_id,
      name: r.registrant_name,
      status: r.status,
      registered: r.registered,
      registeredQuarter: r.registered_quarter,
      ceased: dayOrNone(r.ceased),
      first: r.first_quarter,
      last: r.last_quarter,
      filed: r.quarters_filed,
      nil: r.nil_quarters,
      withClients: r.client_quarters,
      cells: new Map<number, Cell>(),
    };
    byId.set(r.registrant_id, firm);
    firm.cells.set(r.quarter, {
      state: r.state,
      clients: r.clients_named,
      lists: r.lists,
      leftOut: r.left_out,
    });
  }
  const firms = [...byId.values()];
  const officials = new Map(counts.map((c) => [c.quarter, c.registrants]));
  const registrants = officials.get(OFFICIAL);
  if (registrants === undefined)
    throw new Error(`No official count of registrants for ${formatQuarter(OFFICIAL)}`);

  const [first, last] = [
    Math.min(...firms.map((f) => f.first)),
    Math.max(...firms.map((f) => f.last)),
  ];
  const columns = Array.from({ length: last - first + 1 }, (_, i): Column => {
    const quarter = first + i;
    const by = { clients: 0, nil: 0, blank: 0 };
    for (const firm of firms) {
      const cell = firm.cells.get(quarter);
      if (cell !== undefined) by[cell.state] += 1;
    }
    const total = by.clients + by.nil + by.blank;
    return {
      quarter,
      counts: by,
      total,
      first: firms.filter((f) => f.first === quarter).length,
      missing: total === 0,
    };
  });
  const peak = columns.reduce((a, b) => (b.total > a.total ? b : a));
  // First returns by quarter, for the largest step of the staircase after its first.
  const starts = new Map<number, number>();
  for (const f of firms) if (f.first > first) starts.set(f.first, (starts.get(f.first) ?? 0) + 1);
  const [stepQuarter, stepFirms] = [...starts].reduce((a, b) => (b[1] > a[1] ? b : a), [first, 0]);
  const firstNil = firms.filter((f) => f.cells.get(f.first)?.state === "nil").length;
  const grid: Grid = {
    firms,
    columns,
    peak,
    earliestEnd: Math.min(...firms.map((f) => f.last)),
    endEarly: firms.filter((f) => f.last < last).length,
    step: {
      quarter: stepQuarter,
      firms: stepFirms,
      ceased: firms.filter((f) => f.first === stepQuarter && f.status === "ceased").length,
    },
    firstBefore: firms.filter((f) => f.first === f.registeredQuarter - 1).length,
    firstNil,
    later: {
      nil: firms.reduce((sum, f) => sum + f.nil, 0) - firstNil,
      returns: firms.reduce((sum, f) => sum + f.filed, 0) - firms.length,
    },
    official: {
      quarter: OFFICIAL,
      registrants,
      here: columns[OFFICIAL - first]?.total ?? 0,
    },
    officials,
  };

  // The title and the note against the lake as it is now.
  const checks: readonly (readonly [what: string, stated: string, found: string])[] = [
    ["firms with a return", formatCount(STATED.firms), formatCount(firms.length)],
    ["first quarter with a return", formatQuarter(STATED.from), formatQuarter(first)],
    ["last quarter with a return", formatQuarter(STATED.to), formatQuarter(last)],
    [
      "quarters with a return",
      formatCount(STATED.quarters),
      formatCount(columns.filter((c) => !c.missing).length),
    ],
    [
      "quarters without one between them",
      formatCount(STATED.unpublished),
      formatCount(columns.filter((c) => c.missing).length),
    ],
    [
      "earliest quarter a row ends in",
      formatQuarter(STATED.earliestEnd),
      formatQuarter(grid.earliestEnd),
    ],
    [
      "earliest day a profile ceased",
      formatDay(STATED.earliestCeased),
      formatDay(leavers[0]?.ceased ?? NO_DAY),
    ],
    [
      `official count for ${formatQuarter(OFFICIAL)}`,
      formatCount(STATED.official.registrants),
      formatCount(registrants),
    ],
    [
      `firms here for ${formatQuarter(OFFICIAL)}`,
      formatCount(STATED.official.here),
      formatCount(grid.official.here),
    ],
    [
      "first returns for the quarter before registration",
      formatCount(STATED.firstBefore),
      formatCount(grid.firstBefore),
    ],
    ["first returns that say nil", formatCount(STATED.firstNil), formatCount(firstNil)],
    [
      "percent of later returns that say nil",
      formatCount(STATED.laterNil),
      formatCount(Math.round((grid.later.nil / grid.later.returns) * 100)),
    ],
  ];
  const stale = checks.filter(([, stated, found]) => stated !== found);
  if (stale.length > 0)
    throw new Error(
      `the register has changed under this section's words (${stale
        .map(([what, stated, found]) => `${what}: stated ${stated}, now ${found}`)
        .join("; ")}): correct STATED in firm-quarter-grid/load.ts`,
    );
  return grid;
}
