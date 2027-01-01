import type { Bool, Int32, Utf8 } from "apache-arrow";
import {
  RCL,
  groupBy,
  lastQuarter,
  loadFirms,
  loadReturns,
  once,
  read,
  type Firm as Registrant,
} from "../data";
import { formatQuarters } from "../format";

/** A long list of officers: the rule the chart's box is drawn by. */
export const MANY = 100;
/** A band of officers with fewer firms than this has its median drawn dashed. */
export const FEW = 10;

/** One firm with a return for one of the last four quarters. */
export type Firm = Registrant & {
  /** The directors or partners it lists today: not its lobbyists, and 0 for most individuals. */
  readonly officers: number;
  /** Distinct client names on its returns for the last four quarters; 0 if they are all nil. */
  readonly names: number;
  /** How many of the last four quarters it has a return for. */
  readonly quarters: number;
  /** Its returns in all years, and how many of them are nil. */
  readonly returns: number;
  readonly nil: number;
};

/** The firms that list a number of officers within a range, and the middle one's client names. */
export interface Band {
  readonly from: number;
  /** "1", "4 to 5", "100 or more". */
  readonly label: string;
  /** The median of `names` over its firms, those at zero among them. */
  readonly median: number;
  /** Under `FEW` firms: too few for the median to say much. */
  readonly few: boolean;
}

export interface OfficersVsClients {
  /** The last four quarters with returns, as words. */
  readonly period: string;
  /** Most officers first, then most client names. */
  readonly firms: readonly Firm[];
  readonly bands: readonly Band[];
  /** Every officer listed on the register, those of firms that are not plotted too. */
  readonly officers: number;
  /** The firms that list `MANY` officers or more, and whether every one of those is a partner. */
  readonly boxed: readonly Firm[];
  readonly partners: boolean;
  /** The longest list of officers among the firms whose every return, in all years, is nil. */
  readonly notable: Firm | undefined;
}

/** The bands of officers the medians are taken over: `from`, each running to the next. */
const BANDS = [1, 2, 3, 4, 6, 16, MANY] as const;

/**
 * Every firm with a return for the last four quarters: the officers it lists today against the
 * client names on those returns, so both counts describe the same year. `officers` has no date and
 * no id of a person: it is the list as the register showed it on the day it was read.
 */
export const loadOfficersVsClients = once(async (): Promise<OfficersVsClients> => {
  const [profiles, returns, listed, named] = await Promise.all([
    loadFirms(),
    loadReturns(),
    // A partner's role is spelt several ways, "Parner" among them.
    read<{ firm: Utf8; officers: Int32; partners: Bool }>(
      `select registrant_id as firm, count(*)::int as officers,
  bool_and(coalesce(officer_role ilike '%par%ner%', false)) as partners
from ${RCL}.officers group by all`,
      "officers",
    ),
    read<{ firm: Utf8; names: Int32 }>(
      `select registrant_id as firm, count(distinct client_name)::int as names
from ${RCL}.return_clients
where quarter_start > (select max(quarter_start) from ${RCL}.returns) - interval 1 year
group by all`,
      "client names on the last four quarters' returns",
    ),
  ]);
  const officers = new Map(listed.map((row) => [row.firm, row.officers]));
  const names = new Map(named.map((row) => [row.firm, row.names]));
  const last = lastQuarter(returns);
  const firms = [...groupBy(returns, (r) => r.firm)]
    .flatMap(([id, own]): Firm[] => {
      const quarters = new Set(own.map((r) => r.quarter).filter((quarter) => quarter > last - 4));
      const profile = profiles.get(id);
      if (quarters.size === 0 || profile === undefined) return [];
      return [
        {
          ...profile,
          officers: officers.get(id) ?? 0,
          names: names.get(id) ?? 0,
          quarters: quarters.size,
          returns: own.length,
          nil: own.filter((r) => r.outcome === "nil").length,
        },
      ];
    })
    .toSorted(
      (a, b) => b.officers - a.officers || b.names - a.names || a.name.localeCompare(b.name),
    );

  return {
    period: formatQuarters(last - 3, last),
    firms,
    bands: BANDS.map((from, i): Band => {
      const to = (BANDS[i + 1] ?? Infinity) - 1;
      const counts = firms
        .filter((f) => f.officers >= from && f.officers <= to)
        .map((f) => f.names)
        .toSorted((a, b) => a - b);
      const middle = (counts.length - 1) / 2;
      return {
        from,
        label:
          to === Infinity
            ? `${String(from)} or more`
            : to === from
              ? String(from)
              : `${String(from)} to ${String(to)}`,
        median: ((counts[Math.floor(middle)] ?? 0) + (counts[Math.ceil(middle)] ?? 0)) / 2,
        few: counts.length < FEW,
      };
    }),
    officers: listed.reduce((sum, row) => sum + row.officers, 0),
    boxed: firms.filter((f) => f.officers >= MANY),
    partners: listed.filter((row) => row.officers >= MANY).every((row) => row.partners),
    notable: firms.find((f) => f.nil === f.returns),
  };
});
