import type { Bool, Int32 } from "apache-arrow";
import {
  MISSING_QUARTER,
  NOT_MISDATED,
  NOT_POLICY_CONNECT,
  TABLE,
  dayOf,
  quarterOf,
  quarterSql,
  read,
} from "../data";

/**
 * The four general elections since the register began. None of this is in the lake: the days are
 * typed in here. `campaign` is the quarter that holds most of the days from the dissolution of
 * Parliament to polling day; in 2024 that is the quarter before polling day, which fell four days
 * into the next one.
 */
export const ELECTIONS = [
  { campaign: quarterOf(2015, 2), dissolved: dayOf(2015, 3, 30), polled: dayOf(2015, 5, 7) },
  { campaign: quarterOf(2017, 2), dissolved: dayOf(2017, 5, 3), polled: dayOf(2017, 6, 8) },
  { campaign: quarterOf(2019, 4), dissolved: dayOf(2019, 11, 6), polled: dayOf(2019, 12, 12) },
  { campaign: quarterOf(2024, 2), dissolved: dayOf(2024, 5, 30), polled: dayOf(2024, 7, 4) },
] as const satisfies readonly Election[];
export interface Election {
  readonly campaign: number;
  readonly dissolved: number;
  readonly polled: number;
}

/** What a quarter is to the elections: that of a campaign, the one after it, or neither. */
export type Flag = "election" | "after" | "other";
export const FLAGS: Readonly<Record<Flag, string>> = {
  election: "Quarter of a general-election campaign",
  after: "Quarter after",
  other: "Other quarters",
};

/**
 * One quarter against the quarter before it, among the firms with a return in both whose earlier
 * one is not their first: a first return is for the three months before a firm applied, so a firm
 * that has just joined would be measured from before it was on the register.
 */
export interface Change {
  /** year × 4 + quarter − 1: the later quarter of the two. */
  readonly quarter: number;
  readonly flag: Flag;
  /** The election this quarter is the campaign of, or follows. */
  readonly election: Election | undefined;
  /**
   * True of the first comparison alone: every firm's earlier return is its first, so there is
   * nothing else to measure from and all of them are compared.
   */
  readonly fromFirst: boolean;
  /** The firms compared. */
  readonly firms: number;
  /** Client names those firms listed in the quarter before, and in this one. */
  readonly before: number;
  readonly after: number;
  /** (after − before) / before, a fraction. */
  readonly change: number;
  /** Of the firms, those that named a client the quarter before, and those of them that name none now. */
  readonly hadClients: number;
  readonly wentToNone: number;
  /** Those that named none the quarter before, and those of them that name a client now. */
  readonly hadNone: number;
  readonly cameBack: number;
  /** The most clients any one of the firms lost. */
  readonly largestLoss: number;
  /** Firms with a return in both quarters that are left out, the earlier being their first. */
  readonly joiners: number;
  /** Every firm with a return for this quarter, Policy Connect too, and those whose return is nil. */
  readonly filers: number;
  readonly nil: number;
  /**
   * Those of the firms that have a return for the next quarter as well, and their clients in the
   * quarter before, in this one and in the next: no firms where the next quarter has no returns.
   */
  readonly followed: {
    readonly firms: number;
    readonly before: number;
    readonly now: number;
    readonly next: number;
  };
}

/** An election's two quarters. `campaign.followed` follows the firms of the fall into the rise. */
export interface Run {
  readonly election: Election;
  readonly campaign: Change;
  readonly after: Change;
}

export interface Changes {
  /** Every quarter from the first change to the last: the x domain, with the slots that have no change in it. */
  readonly slots: readonly number[];
  readonly changes: readonly Change[];
  /** The slots without a change: the unpublished quarter and the one after, which has nothing to be compared with. */
  readonly gap: readonly number[];
  /** The elections whose two quarters both have a change. */
  readonly runs: readonly Run[];
}

/**
 * Each firm's client names by quarter beside its own quarter before and after, with the nil share
 * of the quarter's returns. A quarter a firm lists twice counts each name once. Policy Connect is
 * left out of the comparison (its change of habit in 2017 Q3 alone would read +162%), and so are
 * the three misdated lists of 2015 Q4.
 */
export async function loadChanges(): Promise<Changes> {
  const rows = await read<{
    quarter: Int32;
    from_first: Bool;
    firms: Int32;
    clients_before: Int32;
    clients_now: Int32;
    had_clients: Int32;
    went_to_none: Int32;
    came_back: Int32;
    largest_loss: Int32;
    followed_firms: Int32;
    followed_before: Int32;
    followed_now: Int32;
    followed_next: Int32;
    joiners: Int32;
    filers: Int32;
    nil: Int32;
  }>(
    `with firm as (
  select registrant_id, ${quarterSql()} as quarter, count(distinct client_name)::int as clients
  from ${TABLE.returns} left join ${TABLE.return_clients} using (registrant_id, quarter_start, return_no)
  where ${NOT_POLICY_CONNECT} and ${NOT_MISDATED}
  group by all
), chain as (
  select quarter, clients as now, lag(clients) over w as before, lead(clients) over w as next,
    quarter - lag(quarter) over w = 1 as paired, lead(quarter) over w - quarter = 1 as followed,
    row_number() over w = 2 as fresh
  from firm
  window w as (partition by registrant_id order by quarter)
), pair as (
  select *, bool_and(fresh) over (partition by quarter) as all_fresh from chain where paired
), change as (
  select quarter, all_fresh as from_first, count(*)::int as firms,
    sum(before)::int as clients_before, sum(now)::int as clients_now,
    count(*) filter (where before > 0)::int as had_clients,
    count(*) filter (where before > 0 and now = 0)::int as went_to_none,
    count(*) filter (where before = 0 and now > 0)::int as came_back,
    greatest(max(before - now), 0)::int as largest_loss,
    count(*) filter (where followed)::int as followed_firms,
    coalesce(sum(before) filter (where followed), 0)::int as followed_before,
    coalesce(sum(now) filter (where followed), 0)::int as followed_now,
    coalesce(sum(next) filter (where followed), 0)::int as followed_next
  from pair
  where all_fresh or not fresh
  group by all
  having sum(before) > 0
), joined as (
  select quarter, count(*)::int as joiners from pair where fresh and not all_fresh group by all
), filed as (
  select quarter, count(*)::int as filers, count(*) filter (where nil)::int as nil
  from (
    select registrant_id, ${quarterSql()} as quarter, bool_and(outcome = 'nil') as nil
    from ${TABLE.returns}
    where ${NOT_MISDATED}
    group by all
  )
  group by all
)
select change.*, coalesce(joined.joiners, 0)::int as joiners, filed.filers, filed.nil
from change inner join filed using (quarter) left join joined using (quarter)
order by quarter`,
    "quarters to compare",
  );
  const changes = rows.map((r): Change => {
    const election = ELECTIONS.find(
      (e) => r.quarter === e.campaign || r.quarter === e.campaign + 1,
    );
    return {
      quarter: r.quarter,
      flag:
        election === undefined ? "other" : r.quarter === election.campaign ? "election" : "after",
      election,
      fromFirst: r.from_first,
      firms: r.firms,
      before: r.clients_before,
      after: r.clients_now,
      change: (r.clients_now - r.clients_before) / r.clients_before,
      hadClients: r.had_clients,
      wentToNone: r.went_to_none,
      hadNone: r.firms - r.had_clients,
      cameBack: r.came_back,
      largestLoss: r.largest_loss,
      joiners: r.joiners,
      filers: r.filers,
      nil: r.nil,
      followed: {
        firms: r.followed_firms,
        before: r.followed_before,
        now: r.followed_now,
        next: r.followed_next,
      },
    };
  });
  const [first, last] = [
    changes[0]?.quarter ?? MISSING_QUARTER,
    changes.at(-1)?.quarter ?? MISSING_QUARTER,
  ];
  const slots = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const held = new Set(changes.map((c) => c.quarter));
  const runs = ELECTIONS.flatMap((election): Run[] => {
    const campaign = changes.find((c) => c.quarter === election.campaign);
    const after = changes.find((c) => c.quarter === election.campaign + 1);
    return campaign === undefined || after === undefined || campaign.followed.before === 0
      ? []
      : [{ election, campaign, after }];
  });
  return { slots, changes, gap: slots.filter((q) => !held.has(q)), runs };
}

/** Where the firms of a campaign's fall stood the quarter after, against the quarter before it: a fraction. */
export const level = (run: Run): number =>
  run.campaign.followed.next / run.campaign.followed.before;
