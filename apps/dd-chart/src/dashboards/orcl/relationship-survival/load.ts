import type { Bool, Int32 } from "apache-arrow";
import { NOT_MISDATED, POLICY_CONNECT, TABLE, quarterSql, read } from "../data";

/** How far the curves are followed: 20 quarters, five years, after the first. */
export const HORIZON = 20;
/**
 * The returns a pair must have after any quarter drawn, 8 quarters, in which to be named again. Its
 * last naming is only known once the register stops, so a pair first named lately looks ended when
 * it may come back: over every pair the first-to-last curve read 59%, 37% and 25% at one, four and
 * eight quarters on, against 64%, 43% and 31% for the pairs old enough to be watched this long.
 */
export const LOOK_AHEAD = 8;

/**
 * What is followed, and the words for it. A run is one firm naming one client name in consecutive
 * published quarters, and ends at the first return without the name. The other count takes the pair
 * of firm and client name whole, from the first quarter that names it to the last, whatever the gaps
 * between. A title takes the main line's share one quarter on and eight quarters on.
 */
export const MEASURES = {
  runs: {
    label: "unbroken runs",
    unit: "run",
    units: "runs",
    title: (second: string, twoYears: string): string =>
      `Policy Connect aside, only ${second} of declared firm-client runs reach a second quarter, and ${twoYears} run past two years`,
    deck: "the share of such runs still unbroken each quarter after the first",
    yTitle: "Share of runs still unbroken",
    still: "still unbroken",
    gone: "of runs are not on the next return",
    not: "a run of declarations, not a contract",
    notContract: "a run of declarations is not a contract",
    means:
      "A run = the same client name on the same firm’s returns in consecutive published quarters.",
    respelt: "a respelt client ends one run and starts another",
  },
  first_to_last: {
    label: "first to last quarter",
    unit: "pair",
    units: "pairs",
    title: (second: string, twoYears: string): string =>
      `Policy Connect aside, ${second} of firm-client pairs are named again after their first quarter, and ${twoYears} are still named two years on or later`,
    deck: "the share of firm-client pairs named that many quarters after the first or later, gaps ignored",
    yTitle: "Share of pairs named then or later",
    still: "named then or later",
    gone: "of pairs are named in one quarter only",
    not: "a span of declarations, not a contract",
    notContract: "a span of declarations is not a contract",
    means:
      "A pair = one firm and one client name, followed from the first quarter that names it to the last, gaps ignored.",
    respelt: "a respelt client is a new pair",
  },
} as const;
export type Measure = keyof typeof MEASURES;

/**
 * The two lines. Policy Connect names each paying member of its parliamentary groups (an inference),
 * so its list is a membership list and is drawn apart.
 */
export const FIRMS = {
  others: { label: "All other firms", gloss: "" },
  policyConnect: { label: "Policy Connect", gloss: "a membership list" },
} as const;
export type Firms = keyof typeof FIRMS;

/**
 * Of the runs that began early enough to be seen this many quarters on, those that go on; of the
 * pairs first named early enough to be watched `LOOK_AHEAD` quarters past the horizon, those named
 * this many quarters on or later.
 */
export interface Share {
  readonly seen: number;
  readonly running: number;
  /** `running` of `seen`, 0 to 1. */
  readonly share: number;
}
/** One step of both curves. */
export interface Point extends Readonly<Record<Firms, Share>> {
  /** Quarters since the firm first named the client: 0 is that quarter itself. */
  readonly quartersOn: number;
}
export interface Survival {
  /** For each count, `HORIZON` + 1 points from 0 quarters on. */
  readonly curves: Readonly<Record<Measure, readonly Point[]>>;
  /** The first and the last quarter with a client row, and the quarters between that have none. */
  readonly first: number;
  readonly last: number;
  readonly unpublished: readonly number[];
  /** The last quarter in which a counted pair was first named: `HORIZON` + `LOOK_AHEAD` published quarters before the last. */
  readonly pairsBy: number;
  /** The counted pairs of every firm but Policy Connect, and those of them with more than one run. */
  readonly pairs: number;
  readonly resumed: number;
}

/** A line's share at a whole number of quarters on; past either end of the curve, the end's. */
export const shareAt = (points: readonly Point[], firms: Firms, quartersOn: number): number =>
  points[Math.max(0, Math.min(points.length - 1, Math.floor(quartersOn)))]?.[firms].share ?? 0;

/** The quarters that have a client row, the lake's own list: `pq` numbers them in this order. */
const PUBLISHED = `select distinct ${quarterSql()} as quarter
from ${TABLE.return_clients}
where ${NOT_MISDATED}
order by quarter`;

/**
 * The runs and the pairs as SQL: `pq` is a pair in a quarter, with the published quarters numbered
 * from 0 in order, so the neighbours of an unpublished one meet; a run is a stretch of consecutive
 * numbers; a pair runs from its first to the quarter after its last, and only the pairs first named
 * `HORIZON` + `LOOK_AHEAD` quarters or more before the last are kept.
 */
const UNITS = `with pq as (
  select distinct registrant_id, client_name,
    (dense_rank() over (order by quarter_start) - 1)::int as ti
  from ${TABLE.return_clients}
  where ${NOT_MISDATED}
), run as (
  select registrant_id, client_name, min(ti) as t0, count(*)::int as len
  from (select *, ti - row_number() over (partition by registrant_id, client_name order by ti) as grp from pq)
  group by registrant_id, client_name, grp
), pair as (
  select registrant_id, client_name, min(t0) as t0, (max(t0 + len) - min(t0))::int as len, count(*) as runs
  from run
  group by registrant_id, client_name
  having min(t0) + ${String(HORIZON + LOOK_AHEAD)} <= (select max(ti) from pq)
), unit as (
  select false as first_to_last, registrant_id = '${POLICY_CONNECT.id}' as pc, t0, len from run
  union all
  select true, registrant_id = '${POLICY_CONNECT.id}', t0, len from pair
)`;

/**
 * Both counts for both lines, a row for each number of quarters on: 42 rows of the 31,275 client
 * rows. A run is counted at k quarters on only if the register goes that far past its first quarter,
 * so one still open at the last quarter is counted as far as it could be seen. A pair is one of a
 * fixed set, so its curve has one denominator throughout.
 */
export async function loadSurvival(): Promise<Survival> {
  const [published, rows] = await Promise.all([
    read<{ quarter: Int32 }>(PUBLISHED, "quarters of returns"),
    read<{
      first_to_last: Bool;
      quarters_on: Int32;
      seen: Int32;
      running: Int32;
      pc_seen: Int32;
      pc_running: Int32;
      pairs: Int32;
      resumed: Int32;
    }>(
      `${UNITS}
select first_to_last, k::int as quarters_on,
  count(*) filter (where not pc and t0 + k <= last)::int as seen,
  count(*) filter (where not pc and t0 + k <= last and len > k)::int as running,
  count(*) filter (where pc and t0 + k <= last)::int as pc_seen,
  count(*) filter (where pc and t0 + k <= last and len > k)::int as pc_running,
  (select count(*) from pair where registrant_id <> '${POLICY_CONNECT.id}')::int as pairs,
  (select count(*) from pair where registrant_id <> '${POLICY_CONNECT.id}' and runs > 1)::int as resumed
from unit
cross join (select unnest(range(0, ${String(HORIZON + 1)})) as k)
cross join (select max(ti) as last from pq)
group by first_to_last, k
order by first_to_last, k`,
      "runs of firm and client",
    ),
  ]);
  const quarters = published.map((r) => r.quarter);
  const [head] = rows;
  const [first] = quarters;
  const last = quarters.at(-1);
  const pairsBy = quarters.at(-1 - HORIZON - LOOK_AHEAD);
  if (head === undefined || first === undefined || last === undefined || pairsBy === undefined)
    throw new Error(
      `Fewer than ${String(HORIZON + LOOK_AHEAD + 1)} quarters of returns: no pair can be followed`,
    );
  const share = (running: number, seen: number): Share => ({
    seen,
    running,
    share: seen === 0 ? 0 : running / seen,
  });
  const curve = (firstToLast: boolean): readonly Point[] =>
    rows
      .filter((r) => r.first_to_last === firstToLast)
      .map((r) => ({
        quartersOn: r.quarters_on,
        others: share(r.running, r.seen),
        policyConnect: share(r.pc_running, r.pc_seen),
      }));
  return {
    curves: { runs: curve(false), first_to_last: curve(true) },
    first,
    last,
    unpublished: Array.from({ length: last - first + 1 }, (_, i) => first + i).filter(
      (q) => !quarters.includes(q),
    ),
    pairsBy,
    pairs: head.pairs,
    resumed: head.resumed,
  };
}
