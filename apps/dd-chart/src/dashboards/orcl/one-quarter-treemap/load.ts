import type { Bool, Int32, Utf8 } from "apache-arrow";
import { LAST_QUARTER, POLICY_CONNECT, TABLE, quarterDate, read } from "../data";

/**
 * Where a firm's register address is, by its postcode area alone: one of London's eight postal
 * districts, or anywhere else. Outer London (KT, TW, HA, EN, SM and the like) is elsewhere.
 */
export type Area = "london" | "elsewhere";
export const AREAS = {
  london: { label: "London address", short: "London" },
  elsewhere: { label: "Elsewhere", short: "Elsewhere" },
} as const satisfies Readonly<Record<Area, { label: string; short: string }>>;
export const AREA_ORDER: readonly Area[] = ["london", "elsewhere"];
/** The postcode areas that count as London, as the SQL tests them. */
export const LONDON_AREAS = ["EC", "WC", "E", "N", "NW", "SE", "SW", "W"] as const;
/** How many of the longest lists the headline counts. */
export const TOP = 10;

/**
 * SQL for a name less a closing Limited, Ltd, LLP or plc. Of a client name in lower case it is the
 * key two returns must share to count as naming the same client: a fold of ours, and the only one,
 * so `Pfizer` and `Pfizer Ltd.` are one name while `BT` and `BT Group` stay two.
 */
const bare = (column: string): string =>
  `regexp_replace(trim(${column}), '[\\s,]+(limited|ltd\\.?|llp|plc)$', '', 'i')`;

/** One client name on one firm's return for the quarter: lobbied for, or paid to. */
export interface Tile {
  /** As the register spells it: free text, so one organisation can be two names. */
  readonly name: string;
  /** The name in lower case less a closing Limited, Ltd, LLP or plc: what a shared name shares. */
  readonly key: string;
  /** The text under "Funded by"; "" where the page shows none, which is not "unfunded". */
  readonly fundedBy: string;
  /** How many firms' returns carry a name of this key this quarter, this one included. */
  readonly firms: number;
}

/** A register entry that filed for the quarter. */
export interface Firm {
  readonly id: string;
  readonly name: string;
  /** The name less a closing Limited, Ltd, LLP or plc, for a label. */
  readonly short: string;
  /** The line after the street, as typed: "London", "LONDON", now and then a district. */
  readonly town: string;
  /** The first half of the postcode: "SW1H". */
  readonly district: string;
  readonly area: Area;
  /** Its client names, those other firms name too first, each group by name; none on a nil return. */
  readonly tiles: readonly Tile[];
  /** How many of its names are on another firm's return too, by their key. */
  readonly shared: number;
  /** How many firms have a longer list: ties share a place. */
  readonly longer: number;
  /** Client names on its list and every longer one. */
  readonly running: number;
  /** One of the `TOP` longest lists; a tie at the last place goes to the first by name. */
  readonly top: boolean;
  /** Policy Connect, whose names are by inference the members of its parliamentary groups. */
  readonly members: boolean;
}

/** A firm that declared a name, and how it spelt it. */
export interface Naming {
  readonly firm: Firm;
  readonly name: string;
}

export interface Quarter {
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** The day the register last served a page of these returns: they are amended in place. */
  readonly asAt: number;
  /** The firms that named clients, longest list first. */
  readonly firms: readonly Firm[];
  /** The firms that filed nil, by name. */
  readonly nil: readonly Firm[];
  /** Every tile: a firm and a name. */
  readonly names: number;
  /** The different spellings among them. */
  readonly distinct: number;
  /** The names (keys) on two or more firms' returns, and the tiles they make. */
  readonly shared: { readonly names: number; readonly tiles: number };
  /**
   * The `TOP` longest lists: the names on them, the length of the last, how many firms outside
   * the ten have a list as long as it, and the same count over every firm but Policy Connect.
   */
  readonly top: {
    readonly names: number;
    readonly last: number;
    readonly tied: number;
    readonly others: { readonly top: number; readonly names: number };
  };
  readonly areas: Readonly<
    Record<Area, { readonly firms: number; readonly names: number; readonly nil: number }>
  >;
  /** For each key, the firms that declared it, longest list first, a firm once. */
  readonly namedBy: ReadonlyMap<string, readonly Naming[]>;
}

/**
 * Everything one quarter of the register holds: each firm that filed, with its address, and each
 * client name on its return. Three reads, 258 firms and 1,357 names for July to September 2026.
 */
export async function loadQuarter(quarter: number = LAST_QUARTER): Promise<Quarter> {
  const [filers, rows, served] = await Promise.all([
    // Every firm with a return that says something. All of them have a profile, so an address; a
    // postcode that is missing or not British would fall under elsewhere.
    read<{ id: Utf8; name: Utf8; short: Utf8; town: Utf8; district: Utf8; london: Bool }>(
      `select g.registrant_id as id, g.registrant_name as name, ${bare("g.registrant_name")} as short,
  coalesce(g.town, '') as town, coalesce(split_part(g.postcode, ' ', 1), '') as district,
  coalesce(regexp_extract(g.postcode, '^([A-Z]{1,2})[0-9]', 1) in (${LONDON_AREAS.map((a) => `'${a}'`).join(", ")}), false) as london
from ${TABLE.registrants} as g
where g.registrant_id in (
  select registrant_id from ${TABLE.returns}
  where quarter_start = ${quarterDate(quarter)} and outcome in ('clients', 'nil'))
order by lower(g.registrant_name)`,
      "returns for the quarter",
    ),
    // A name is on a return once, so the firms of a key are the returns that carry it.
    read<{ firm: Utf8; name: Utf8; key: Utf8; funded_by: Utf8; firms: Int32 }>(
      `with named as (
  select registrant_id as firm, client_name as name, lower(${bare("client_name")}) as key,
    coalesce(funded_by, '') as funded_by
  from ${TABLE.return_clients}
  where quarter_start = ${quarterDate(quarter)})
select *, count(distinct firm) over (partition by key)::int as firms
from named
order by firms desc, lower(name)`,
      "client names for the quarter",
    ),
    // A timestamp with a zone, taken as its day in UTC whatever zone the browser is in.
    read<{ day: Int32 }>(
      `select floor(epoch(max(dd_as_at_date)) / 86400)::int as day
from ${TABLE.returns}
where quarter_start = ${quarterDate(quarter)} and outcome in ('clients', 'nil')
having count(*) > 0`,
      "returns for the quarter",
    ),
  ]);
  const tilesOf = new Map<string, Tile[]>();
  for (const r of rows) {
    const tile: Tile = { name: r.name, key: r.key, fundedBy: r.funded_by.trim(), firms: r.firms };
    tilesOf.set(r.firm, [...(tilesOf.get(r.firm) ?? []), tile]);
  }
  // Longest list first; the SQL's order by name breaks the ties.
  const listed = filers
    .map((f) => ({ ...f, tiles: tilesOf.get(f.id) ?? [] }))
    .toSorted((a, b) => b.tiles.length - a.tiles.length);
  const withNames = listed.filter((f) => f.tiles.length > 0).length;
  let running = 0;
  const all = listed.map((f, i): Firm => {
    running += f.tiles.length;
    return {
      id: f.id,
      name: f.name,
      short: f.short,
      town: f.town,
      district: f.district,
      area: f.london ? "london" : "elsewhere",
      tiles: f.tiles,
      shared: f.tiles.filter((t) => t.firms > 1).length,
      longer: listed.findIndex((o) => o.tiles.length === f.tiles.length),
      running,
      top: i < Math.min(TOP, withNames),
      members: f.id === POLICY_CONNECT.id,
    };
  });
  const firms = all.slice(0, withNames);
  const nil = all.slice(withNames);
  const namedBy = new Map<string, Naming[]>();
  for (const firm of firms)
    for (const tile of firm.tiles) {
      const by = namedBy.get(tile.key) ?? [];
      if (!by.some((n) => n.firm === firm))
        namedBy.set(tile.key, [...by, { firm, name: tile.name }]);
    }
  const sum = (of: readonly Firm[]): number => of.reduce((total, f) => total + f.tiles.length, 0);
  const count = (area: Area) => ({
    firms: firms.filter((f) => f.area === area).length,
    names: sum(firms.filter((f) => f.area === area)),
    nil: nil.filter((f) => f.area === area).length,
  });
  const top = firms.filter((f) => f.top);
  const last = top.at(-1)?.tiles.length ?? 0;
  const others = firms.filter((f) => !f.members);
  return {
    quarter,
    asAt: served[0]?.day ?? 0,
    firms,
    nil,
    names: running,
    distinct: new Set(rows.map((r) => r.name)).size,
    shared: {
      names: [...namedBy.values()].filter((by) => by.length > 1).length,
      tiles: firms.reduce((total, f) => total + f.shared, 0),
    },
    top: {
      names: sum(top),
      last,
      tied: firms.filter((f) => !f.top && f.tiles.length === last).length,
      others: { top: sum(others.slice(0, TOP)), names: sum(others) },
    },
    areas: { london: count("london"), elsewhere: count("elsewhere") },
    namedBy,
  };
}
