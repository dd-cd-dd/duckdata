import type { Bool, Int32, Utf8 } from "apache-arrow";
import {
  MISSING_QUARTER,
  POLICY_CONNECT,
  RCL,
  TENURE,
  foldedNameSql,
  lastQuarter,
  loadFirms,
  loadReturns,
  once,
  quarterDate,
  quarterSql,
  read,
  tenureOf,
  type Firm,
} from "../data";

/** One declaration of the quarter: a client name on one firm's return. */
export interface Tile {
  readonly firm: Firm;
  /** The client name as typed. */
  readonly name: string;
  /** The quarters up to this one for which the firm named exactly this name, this one among them. */
  readonly quarters: number;
  /** The first of those quarters. */
  readonly first: number;
  /** Whether the firm's return for the quarter before carries the name too. */
  readonly previous: boolean;
  /**
   * Whether the firm named it for the quarter before and the quarter after the one that was not
   * published, which `quarters` cannot count.
   */
  readonly acrossMissing: boolean;
  /** Whether the name is new to the firm with spellings folded too (`foldedNameSql`). */
  readonly firstFolded: boolean;
  /** The text under "Funded by", or "". */
  readonly fundedBy: string;
  /** The other firms whose return for the quarter carries exactly this name. */
  readonly also: readonly Firm[];
}

/** One firm's return for the quarter: its declarations, longest-standing first. */
export interface List {
  readonly firm: Firm;
  readonly tiles: readonly Tile[];
  /** How many of them fall in each step of `TENURE`. */
  readonly split: readonly number[];
  /** The firm's first quarter with a client name. */
  readonly began: number;
  readonly policyConnect: boolean;
}

/** A quarter's declarations, and how many of them named a client name for the first time. */
export interface Count {
  readonly quarter: number;
  readonly declarations: number;
  readonly firstTime: number;
}

export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** The firms that named clients, longest list first. */
  readonly lists: readonly List[];
  /** The firms that filed a nil return, by name. */
  readonly nil: readonly Firm[];
  /** Every return for the quarter, whatever it says. */
  readonly returns: number;
  readonly declarations: number;
  /** The different client names among them. */
  readonly names: number;
  /** The declarations in each step of `TENURE`. */
  readonly split: readonly number[];
  /** Every quarter up to this one, in order. */
  readonly history: readonly Count[];
}

/** How many of `tiles` fall in each step of `TENURE`. */
export const splitOf = (tiles: readonly Tile[]): readonly number[] =>
  TENURE.map((bin) => tiles.filter((t) => tenureOf(t.quarters) === bin).length);

/**
 * Everything the last quarter of the register holds: each firm that filed, each client name on its
 * return and for how many quarters the firm has named it. Two reads beside the page's shared ones.
 */
export const loadQuarter: () => Promise<Quarter> = once(async () => {
  const returns = await loadReturns();
  const quarter = lastQuarter(returns);
  const named = `select registrant_id as firm, client_name as name, ${foldedNameSql("client_name")} as folded,
    ${quarterSql()} as quarter
  from ${RCL}.return_clients
  where quarter_start <= ${quarterDate(quarter)}`;
  const [firms, rows, history] = await Promise.all([
    loadFirms(),
    // A declaration of the quarter with its pair's past: the same firm and exactly the same name.
    read<{
      firm: Utf8;
      name: Utf8;
      funded_by: Utf8;
      quarters: Int32;
      since: Int32;
      previous: Bool;
      across: Bool;
      since_folded: Int32;
      began: Int32;
    }>(
      `with named as (${named}),
exact as (
  select firm, name, count(distinct quarter)::int as quarters, min(quarter)::int as since,
    bool_or(quarter = ${String(quarter - 1)}) as previous,
    bool_or(quarter = ${String(MISSING_QUARTER - 1)})
      and bool_or(quarter = ${String(MISSING_QUARTER + 1)}) as across
  from named group by all),
spelt as (select firm, folded, min(quarter)::int as since_folded from named group by all),
began as (select firm, min(quarter)::int as began from named group by all)
select n.firm, n.name, coalesce(trim(c.funded_by), '') as funded_by, e.quarters, e.since, e.previous,
  e.across, s.since_folded, b.began
from named as n
join ${RCL}.return_clients as c
  on c.registrant_id = n.firm and c.client_name = n.name and c.quarter_start = ${quarterDate(quarter)}
join exact as e on e.firm = n.firm and e.name = n.name
join spelt as s on s.firm = n.firm and s.folded = n.folded
join began as b on b.firm = n.firm
where n.quarter = ${String(quarter)}
order by e.quarters desc, lower(n.name), n.name`,
      "declarations for the quarter",
    ),
    read<{ quarter: Int32; declarations: Int32; first_time: Int32 }>(
      `with named as (${named}),
dated as (select quarter, min(quarter) over (partition by firm, name) as since from named)
select quarter, count(*)::int as declarations,
  (count(*) filter (where quarter = since))::int as first_time
from dated group by quarter order by quarter`,
      "declarations by quarter",
    ),
  ]);
  const firmOf = (id: string): Firm => {
    const firm = firms.get(id);
    if (firm === undefined) throw new Error(`No firm ${id}`);
    return firm;
  };
  const namers = new Map<string, Firm[]>();
  for (const r of rows) namers.set(r.name, [...(namers.get(r.name) ?? []), firmOf(r.firm)]);
  const tilesOf = new Map<string, Tile[]>();
  const beganOf = new Map<string, number>();
  for (const r of rows) {
    const firm = firmOf(r.firm);
    const tile: Tile = {
      firm,
      name: r.name,
      quarters: r.quarters,
      first: r.since,
      previous: r.previous,
      acrossMissing: r.across,
      firstFolded: r.since_folded === quarter,
      fundedBy: r.funded_by,
      also: (namers.get(r.name) ?? []).filter((f) => f !== firm),
    };
    tilesOf.set(firm.id, [...(tilesOf.get(firm.id) ?? []), tile]);
    beganOf.set(firm.id, r.began);
  }
  // `firms` is in order of name, which breaks the ties.
  const lists = [...firms.values()]
    .flatMap((firm): List[] => {
      const tiles = tilesOf.get(firm.id);
      return tiles === undefined
        ? []
        : [
            {
              firm,
              tiles,
              split: splitOf(tiles),
              began: beganOf.get(firm.id) ?? quarter,
              policyConnect: firm.id === POLICY_CONNECT.id,
            },
          ];
    })
    .toSorted((a, b) => b.tiles.length - a.tiles.length);
  const filed = returns.filter((r) => r.quarter === quarter);
  const nil = new Set(filed.filter((r) => r.outcome === "nil").map((r) => r.firm));
  const tiles = lists.flatMap((l) => l.tiles);
  return {
    quarter,
    lists,
    nil: [...firms.values()].filter((f) => nil.has(f.id) && !tilesOf.has(f.id)),
    returns: filed.length,
    declarations: tiles.length,
    names: namers.size,
    split: splitOf(tiles),
    history: history.map((h) => ({
      quarter: h.quarter,
      declarations: h.declarations,
      firstTime: h.first_time,
    })),
  };
});
