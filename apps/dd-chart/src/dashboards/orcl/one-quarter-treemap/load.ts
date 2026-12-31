import type { Int32, Utf8 } from "apache-arrow";
import {
  NOT_MISDATED,
  RCL,
  TENURE,
  groupBy,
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
  /** The quarters for which the firm has named exactly this name, this one among them. */
  readonly quarters: number;
  /** The first of those quarters. */
  readonly first: number;
  /** The text under "Funded by", or "". */
  readonly fundedBy: string;
  /** The other firms that named exactly this name for the quarter: "Lowick, PLMR", or "". */
  readonly also: string;
}

/** One firm's return for the quarter: its declarations, longest-standing first. */
export interface List {
  readonly firm: Firm;
  readonly tiles: readonly Tile[];
}

export interface Quarter {
  readonly quarter: number;
  /** The firms that named clients, longest list first. */
  readonly lists: readonly List[];
  /** The firms that filed a nil return, by name. */
  readonly nil: readonly Firm[];
  readonly declarations: number;
  /** The different client names among them. */
  readonly names: number;
}

/** How many of `tiles` fall in each step of `TENURE`. */
export const splitOf = (tiles: readonly Tile[]) =>
  TENURE.map(({ label, colour }, i) => ({
    label,
    colour,
    count: tiles.filter((t) => tenureOf(t.quarters) === TENURE[i]).length,
  }));

/** The newest quarter: each firm that filed, and each client name on its return with its past there. */
export const loadQuarter = once(async (): Promise<Quarter> => {
  const returns = await loadReturns();
  const quarter = lastQuarter(returns);
  const now = `quarter_start = ${quarterDate(quarter)}`;
  const [firms, rows] = await Promise.all([
    loadFirms(),
    read<{ id: Utf8; name: Utf8; quarters: Int32; first: Int32; fundedBy: Utf8 }>(
      `select registrant_id as id, client_name as name, count(distinct quarter_start)::int as quarters,
  min(${quarterSql()}) as first, coalesce(max(trim(funded_by)) filter (${now}), '') as "fundedBy"
from ${RCL}.return_clients
where ${NOT_MISDATED}
group by id, name
having bool_or(${now})
order by quarters desc, lower(name), name`,
      "declarations for the quarter",
    ),
  ]);
  const byFirm = groupBy(rows, (r) => r.id);
  const byName = groupBy(rows, (r) => r.name);
  const nil = new Set(
    returns.filter((r) => r.quarter === quarter && r.outcome === "nil").map((r) => r.firm),
  );
  return {
    quarter,
    // `firms` is in order of name, which breaks the ties.
    lists: [...firms.values()]
      .map((firm) => ({
        firm,
        tiles: (byFirm.get(firm.id) ?? []).map((row) => ({
          ...row,
          firm,
          also: (byName.get(row.name) ?? [])
            .flatMap(({ id }) => (id === firm.id ? [] : (firms.get(id)?.short ?? [])))
            .join(", "),
        })),
      }))
      .filter((list) => list.tiles.length > 0)
      .toSorted((a, b) => b.tiles.length - a.tiles.length),
    nil: [...firms.values()].filter((f) => nil.has(f.id) && !byFirm.has(f.id)),
    declarations: rows.length,
    names: byName.size,
  };
});
