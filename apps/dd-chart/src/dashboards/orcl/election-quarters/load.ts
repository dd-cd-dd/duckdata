import type { Bool, Int32 } from "apache-arrow";
import { query } from "../../../access";
import { ELECTIONS, NOT_MISDATED, POLICY_CONNECT, RCL, once, quarterSql, read } from "../data";

/** What a quarter is to a general election: that of its campaign, the one after it, or neither. */
export type Role = "campaign" | "after" | "other";

/**
 * One quarter against the quarter before it, among the firms with a return in both whose earlier
 * one is not their first: a first return is for the three months before a firm applied, so a firm
 * that has just joined would be measured from before it was on the register.
 */
export interface Change {
  /** year × 4 + quarter − 1: the later quarter of the two. */
  readonly quarter: number;
  readonly role: Role;
  /**
   * True of the first comparison alone (2015 Q2): every firm's earlier return is its first, so
   * there is nothing else to measure from and all of them are compared.
   */
  readonly fromFirst: boolean;
  /** The firms compared. */
  readonly firms: number;
  /** Client names those firms listed in the quarter before, and in this one. */
  readonly before: number;
  readonly now: number;
  /** now / before − 1, a fraction. */
  readonly change: number;
}

/** A general election with a change for its campaign's quarter and for the quarter after. */
export interface Election {
  /** Polling day, typed in (`ELECTIONS` of data.ts). */
  readonly day: number;
  readonly campaign: Change;
  readonly after: Change;
  /**
   * The firms of the campaign's change that have a return for the quarter after as well: their
   * client names in the quarter before the campaign and in the quarter after it, and the second
   * over the first. Where the rise ended, against where the fall began.
   */
  readonly level: {
    readonly firms: number;
    readonly before: number;
    readonly after: number;
    readonly share: number;
  };
  /**
   * The same calendar quarter as the campaign's in the other years: the largest fall and the
   * largest rise among them, and how many they are. Only the campaign quarters and the quarters
   * after them are left out, so a year with an election in another quarter is among them.
   */
  readonly season: { readonly low: Change; readonly high: Change; readonly years: number };
}

/** The Registrar's quarterly file for a campaign quarter beside the file for the quarter before. */
export interface FileCheck {
  readonly quarter: number;
  /** Declarations in the two files, every firm in them counted, Policy Connect too. */
  readonly before: number;
  readonly now: number;
}

export interface Changes {
  /** Every quarter from the first change to the last: the x domain, with the slots that have no change in it. */
  readonly slots: readonly number[];
  readonly changes: readonly Change[];
  /** The slots without a change: the unpublished quarter and the one after, which has nothing to be compared with. */
  readonly gap: readonly number[];
  readonly elections: readonly Election[];
  /** The campaign quarters that a whole quarterly file covers, with a whole one for the quarter before. */
  readonly files: readonly FileCheck[];
}

/**
 * Each firm's distinct client names by quarter beside its own quarter before and after. A quarter a
 * firm lists twice counts each name once. Policy Connect is left out (from 2017 Q3 it names
 * hundreds of clients a quarter, so its change of habit would swamp every other firm's), and so
 * are the three misdated lists of 2015 Q4. The quarterly files, which keep an earlier state of
 * the returns from 2023 on, are counted beside it.
 */
export const loadChanges = once(async (): Promise<Changes> => {
  const [rows, files] = await Promise.all([
    read<{
      quarter: Int32;
      from_first: Bool;
      firms: Int32;
      clients_before: Int32;
      clients_now: Int32;
      followed_firms: Int32;
      followed_before: Int32;
      followed_next: Int32;
    }>(
      `with firm as (
  select registrant_id, ${quarterSql()} as quarter, count(distinct client_name)::int as clients
  from ${RCL}.returns left join ${RCL}.return_clients using (registrant_id, quarter_start, return_no)
  where registrant_id <> '${POLICY_CONNECT.id}' and ${NOT_MISDATED}
  group by all
), chain as (
  select quarter, clients as now, lag(clients) over w as before, lead(clients) over w as next,
    quarter - lag(quarter) over w = 1 as paired, lead(quarter) over w - quarter = 1 as followed,
    row_number() over w = 2 as fresh
  from firm
  window w as (partition by registrant_id order by quarter)
), pair as (
  select *, bool_and(fresh) over (partition by quarter) as all_fresh from chain where paired
)
select quarter, all_fresh as from_first, count(*)::int as firms,
  sum(before)::int as clients_before, sum(now)::int as clients_now,
  count(*) filter (where followed)::int as followed_firms,
  coalesce(sum(before) filter (where followed), 0)::int as followed_before,
  coalesce(sum(next) filter (where followed), 0)::int as followed_next
from pair
where all_fresh or not fresh
group by all
having sum(before) > 0
order by quarter`,
      "quarters to compare",
    ),
    query<{ quarter: Int32; declarations: Int32 }>(
      `select ${quarterSql()} as quarter, count(*)::int as declarations
from ${RCL}.quarterly_file_clients
where not partial_file
group by all`,
    ),
  ]);
  const campaigns = new Set<number>(ELECTIONS.days.map((e) => e.campaign));
  const changes = rows.map((r): Change => ({
    quarter: r.quarter,
    role: campaigns.has(r.quarter) ? "campaign" : campaigns.has(r.quarter - 1) ? "after" : "other",
    fromFirst: r.from_first,
    firms: r.firms,
    before: r.clients_before,
    now: r.clients_now,
    change: r.clients_now / r.clients_before - 1,
  }));
  const elections = ELECTIONS.days.flatMap((e): Election[] => {
    const row = rows.find((r) => r.quarter === e.campaign);
    const campaign = changes.find((c) => c.quarter === e.campaign);
    const after = changes.find((c) => c.quarter === e.campaign + 1);
    const season = changes
      .filter((c) => c.role === "other" && c.quarter % 4 === e.campaign % 4)
      .toSorted((a, b) => a.change - b.change);
    const [low, high] = [season[0], season.at(-1)];
    return row === undefined ||
      campaign === undefined ||
      after === undefined ||
      low === undefined ||
      high === undefined ||
      row.followed_before === 0
      ? []
      : [
          {
            day: e.day,
            campaign,
            after,
            level: {
              firms: row.followed_firms,
              before: row.followed_before,
              after: row.followed_next,
              share: row.followed_next / row.followed_before,
            },
            season: { low, high, years: season.length },
          },
        ];
  });
  const [first, last] = [changes[0]?.quarter ?? 0, changes.at(-1)?.quarter ?? 0];
  const slots = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const held = new Set(changes.map((c) => c.quarter));
  const filed = new Map(files.map((f) => [f.quarter, f.declarations]));
  return {
    slots,
    changes,
    gap: slots.filter((q) => !held.has(q)),
    elections,
    files: elections.flatMap((e): FileCheck[] => {
      const [before, now] = [filed.get(e.campaign.quarter - 1), filed.get(e.campaign.quarter)];
      return before === undefined || now === undefined
        ? []
        : [{ quarter: e.campaign.quarter, before, now }];
    }),
  };
});
