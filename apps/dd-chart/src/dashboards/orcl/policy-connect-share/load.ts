import type { Bool, Int32, Utf8 } from "apache-arrow";
import {
  MISSING_QUARTER,
  NOT_MISDATED,
  NOT_POLICY_CONNECT,
  NO_DAY,
  POLICY_CONNECT,
  TABLE,
  dayOf,
  daySql,
  quarterOf,
  quarterSql,
  quarterYear,
  read,
} from "../data";
import { formatDay, formatQuarter } from "../format";

/** What the y axis counts: client rows, or each band's share of the quarter's rows. */
export type Show = "rows" | "share";

/** The quarter of 2024 in which the general election was called (22 May) and Parliament dissolved. */
const ELECTION_CALLED = quarterOf(2024, 2);
/** Policy Connect holds "nearly half" of a quarter's rows while its share stays above this. */
const NEARLY_HALF = 0.4;
/**
 * The first quarter after the long list arrives to end on a 31 March, the day a statement of
 * accounts counts the registrants: 2018 Q1, where the firms still shown are set beside that count.
 */
const OFFICIAL = quarterOf(quarterYear(POLICY_CONNECT.from) + 1, 1);
/** SQL true for Policy Connect alone, on a table with `registrant_id`. */
const POLICY_CONNECT_ONLY = `registrant_id = '${POLICY_CONNECT.id}'`;

/** One quarter's client rows: a client named by a firm for the quarter, once however often. */
export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** Rows on Policy Connect's return. */
  readonly policyConnect: number;
  /** Rows on the returns of every other firm. */
  readonly others: number;
  /** How many other firms named a client. */
  readonly firms: number;
  /** The longest list of any other firm. */
  readonly largest: number;
  /** Whose list that is, under today's name; more than one firm where they tie. */
  readonly largestFirms: string;
  readonly total: number;
  /** Policy Connect's fraction of the quarter's rows, and the longest other list's: 0 of nothing. */
  readonly share: number;
  readonly largestShare: number;
  /** Firms with a return for the quarter, Policy Connect among them, and those whose return says nil. */
  readonly filed: number;
  readonly nil: number;
  /** Policy Connect's own return says nil. */
  readonly policyConnectNil: boolean;
  /** No profile shows the quarter: nothing was published, which is not nothing declared. */
  readonly missing: boolean;
}

/** A quarter beside the one before it. */
export interface Step {
  readonly before: Quarter;
  readonly at: Quarter;
}

export interface Register {
  /** Every quarter from the first with a client row to the last, the unpublished one among them. */
  readonly quarters: readonly Quarter[];
  /** The most rows any quarter has. */
  readonly peak: number;
  /** The quarter Policy Connect began to list hundreds of clients. */
  readonly arrival: Step;
  /** The largest fall of its list from one published quarter to the next. */
  readonly fall: Step;
  /**
   * From its arrival, the unbroken run of quarters in which it has over two fifths of the rows: the
   * last of them, the least and the most of a quarter it has, and its part of all their rows.
   */
  readonly plateau: {
    readonly to: number;
    readonly low: number;
    readonly high: number;
    readonly share: number;
  };
  /** The quarter the 2024 general election was called in, beside the one before. */
  readonly election: Step;
  readonly latest: Quarter;
  /** The earliest day a profile ceased: a firm that left before it is on the register no more. */
  readonly earliestCeased: number;
  /**
   * What that costs: the firms with a return here for a quarter that ends on a 31 March, and the
   * registrants the statement of accounts counts on that day.
   */
  readonly official: {
    readonly quarter: number;
    readonly day: number;
    readonly here: number;
    readonly registrants: number;
  };
  /** Policy Connect's client names, and those of them another firm names too, letter for letter. */
  readonly names: { readonly all: number; readonly shared: number };
}

/**
 * Client rows by quarter, Policy Connect's apart from every other firm's, with the longest list of
 * any other firm. A firm's list is the names it gives for a quarter: where it shows the quarter
 * twice, a name on both returns is one row (2 rows of T&I Communications fall away). The three
 * returns of 2015 Q4 that hold clients of 2020-21 are left out (11 rows). Beside them, what the
 * section's words need: who filed and who said nil, the official size of the register, the first
 * profile to cease and the names Policy Connect shares.
 */
export async function loadRegister(): Promise<Register> {
  const official = dayOf(quarterYear(OFFICIAL), 3, 31);
  const [rows, returns, [facts]] = await Promise.all([
    read<{
      quarter: Int32;
      policy_connect: Int32;
      others: Int32;
      firms: Int32;
      largest: Int32;
      largest_firms: Utf8;
    }>(
      `with lists as (
  select ${quarterSql()} as period, ${NOT_POLICY_CONNECT} as other,
    any_value(registrant_name) as firm, count(distinct client_name)::int as n
  from ${TABLE.return_clients}
  where ${NOT_MISDATED}
  group by period, registrant_id
), marked as (
  select *, max(n) filter (where other) over (partition by period) as largest from lists
)
select period as quarter,
  coalesce(sum(n) filter (where not other), 0)::int as policy_connect,
  coalesce(sum(n) filter (where other), 0)::int as others,
  count(*) filter (where other)::int as firms,
  coalesce(max(largest), 0)::int as largest,
  coalesce(string_agg(firm, ' and ' order by firm) filter (where other and n = largest), '') as largest_firms
from marked
group by period
order by period`,
      "client rows by quarter",
    ),
    read<{ quarter: Int32; filed: Int32; nil: Int32; policy_connect_nil: Bool }>(
      `select ${quarterSql()} as quarter, count(distinct registrant_id)::int as filed,
  count(distinct registrant_id) filter (where outcome = 'nil')::int as nil,
  coalesce(bool_or(outcome = 'nil') filter (where ${POLICY_CONNECT_ONLY}), false) as policy_connect_nil
from ${TABLE.returns}
where ${NOT_MISDATED}
group by all`,
      "returns by quarter",
    ),
    read<{ names: Int32; shared: Int32; earliest_ceased: Int32; registrants: Int32 }>(
      `with mine as (
  select distinct client_name from ${TABLE.return_clients} where ${POLICY_CONNECT_ONLY} and ${NOT_MISDATED}
), theirs as (
  select distinct client_name from ${TABLE.return_clients} where ${NOT_POLICY_CONNECT} and ${NOT_MISDATED}
)
select (select count(*) from mine)::int as names,
  (select count(*) from (select client_name from mine intersect select client_name from theirs))::int as shared,
  coalesce((select min(${daySql("ceased_on")}) from ${TABLE.registrants}), ${String(NO_DAY)})::int as earliest_ceased,
  coalesce((select max(registrants) from ${TABLE.accounts_years}
    where ${daySql("year_end")} = ${String(official)}), 0)::int as registrants`,
      "client names of Policy Connect",
    ),
  ]);
  if (facts === undefined || facts.earliest_ceased === NO_DAY || facts.registrants === 0)
    throw new Error(
      `No profile has ceased, or no statement of accounts counts the registrants at ${formatDay(official)}`,
    );
  const byQuarter = new Map(rows.map((r) => [r.quarter, r]));
  const filing = new Map(returns.map((r) => [r.quarter, r]));
  const [first, last] = [rows[0]?.quarter ?? 0, rows.at(-1)?.quarter ?? 0];
  const quarters = Array.from({ length: last - first + 1 }, (_, i): Quarter => {
    const quarter = first + i;
    const [r, f] = [byQuarter.get(quarter), filing.get(quarter)];
    const [policyConnect, others, largest] = [
      r?.policy_connect ?? 0,
      r?.others ?? 0,
      r?.largest ?? 0,
    ];
    const total = policyConnect + others;
    return {
      quarter,
      policyConnect,
      others,
      firms: r?.firms ?? 0,
      largest,
      largestFirms: r?.largest_firms ?? "",
      total,
      share: total === 0 ? 0 : policyConnect / total,
      largestShare: total === 0 ? 0 : largest / total,
      filed: f?.filed ?? 0,
      nil: f?.nil ?? 0,
      policyConnectNil: f?.policy_connect_nil ?? false,
      missing: quarter === MISSING_QUARTER,
    };
  });
  const at = (quarter: number): Quarter => {
    const found = quarters[quarter - first];
    if (found === undefined || found.missing)
      throw new Error(`No client rows for ${formatQuarter(quarter)}`);
    return found;
  };
  const steps = quarters
    .slice(1)
    .map((q, i): Step => ({ before: quarters[i] ?? q, at: q }))
    .filter((s) => !s.before.missing && !s.at.missing);
  const fall = steps.reduce((most, s) =>
    s.at.policyConnect - s.before.policyConnect < most.at.policyConnect - most.before.policyConnect
      ? s
      : most,
  );
  const since = quarters.slice(POLICY_CONNECT.from - first);
  const end = since.findIndex((q) => q.share <= NEARLY_HALF);
  const held = since.slice(0, end === -1 ? since.length : end);
  if (held.length === 0)
    throw new Error(
      `Policy Connect has no more than two fifths of the client rows of ${formatQuarter(POLICY_CONNECT.from)}`,
    );
  const sum = (of: (q: Quarter) => number): number => held.reduce((all, q) => all + of(q), 0);
  return {
    quarters,
    peak: Math.max(...quarters.map((q) => q.total)),
    arrival: { before: at(POLICY_CONNECT.from - 1), at: at(POLICY_CONNECT.from) },
    fall,
    plateau: {
      to: POLICY_CONNECT.from + held.length - 1,
      low: Math.min(...held.map((q) => q.share)),
      high: Math.max(...held.map((q) => q.share)),
      share: sum((q) => q.policyConnect) / sum((q) => q.total),
    },
    election: { before: at(ELECTION_CALLED - 1), at: at(ELECTION_CALLED) },
    latest: at(last),
    earliestCeased: facts.earliest_ceased,
    official: {
      quarter: OFFICIAL,
      day: official,
      here: at(OFFICIAL).filed,
      registrants: facts.registrants,
    },
    names: { all: facts.names, shared: facts.shared },
  };
}
