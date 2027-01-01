import type { Float64, Int32 } from "apache-arrow";
import { ELECTIONS, NOT_MISDATED, POLICY_CONNECT, RCL, once, quarterSql, read } from "../data";

/** One quarter against the quarter before it, among the firms with a return in both. */
export interface Change {
  /** year × 4 + quarter − 1: the later quarter of the two. */
  readonly quarter: number;
  /** What the quarter is to a general election: that of its campaign, the one after it, or neither. */
  readonly role: "campaign" | "after" | "other";
  /** True of the first comparison alone, where every firm's earlier return is its first. */
  readonly fromFirst: boolean;
  readonly firms: number;
  /** Client names those firms listed in the quarter before, and in this one. */
  readonly before: number;
  readonly now: number;
  /** now / before − 1, a fraction. */
  readonly change: number;
  /** Those of the firms with a return for the next quarter too. */
  readonly stayed: number;
  /** Their client names in the next quarter over those in the quarter before; 0 where there are none. */
  readonly level: number;
}

/** A general election with a change for its campaign's quarter and for the quarter after. */
export interface Election {
  /** Polling day, typed in (`ELECTIONS` of data.ts). */
  readonly day: number;
  readonly campaign: Change;
  readonly after: Change;
  /** The largest fall and rise in the campaign's calendar quarter of other years, election quarters left out. */
  readonly low: number;
  readonly high: number;
}

export interface Changes {
  readonly changes: readonly Change[];
  readonly elections: readonly Election[];
}

/**
 * Each firm's distinct client names by quarter beside its own quarter before and after. A firm's
 * first return is for the three months before it applied, so no change is measured from one, save
 * in the first comparison, which has nothing else. Policy Connect is left out: from 2017 Q3 it
 * names hundreds of clients a quarter and would swamp every other firm.
 */
export const loadChanges = once(async (): Promise<Changes> => {
  const rows = await read<{
    quarter: Int32;
    firms: Int32;
    before: Int32;
    now: Int32;
    stayed: Int32;
    level: Float64;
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
)
select quarter, count(*)::int as firms, sum(before)::int as before, sum(now)::int as now,
  count(*) filter (where followed)::int as stayed,
  coalesce(sum(next) filter (where followed) / sum(before) filter (where followed), 0) as level
from chain
where paired and (not fresh or quarter = (select min(quarter) + 1 from firm))
group by quarter
order by quarter`,
    "quarters to compare",
  );
  const campaigns = new Set<number>(ELECTIONS.days.map((e) => e.campaign));
  const changes = rows.map((r, i): Change => ({
    ...r,
    role: campaigns.has(r.quarter) ? "campaign" : campaigns.has(r.quarter - 1) ? "after" : "other",
    fromFirst: i === 0,
    change: r.now / r.before - 1,
  }));
  const elections = ELECTIONS.days.flatMap(({ day, campaign: quarter }): Election[] => {
    const campaign = changes.find((c) => c.quarter === quarter);
    const after = changes.find((c) => c.quarter === quarter + 1);
    if (campaign === undefined || after === undefined) return [];
    const season = changes
      .filter((c) => c.role === "other" && c.quarter % 4 === quarter % 4)
      .map((c) => c.change);
    return [{ day, campaign, after, low: Math.min(...season), high: Math.max(...season) }];
  });
  return { changes, elections };
});
