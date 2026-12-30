import type { Int32, Utf8 } from "apache-arrow";
import {
  CRAWL_DAY,
  IN_LATEST_FOUR,
  LATEST_FOUR,
  TABLE,
  loadFirms,
  loadReturns,
  once,
  read,
} from "../data";

/** A long list of officers: the rule the chart's box is drawn by. */
export const MANY = 100;
/** A band of officers with fewer firms than this has its median drawn dashed. */
export const FEW = 10;

/** One firm with a return for one of the last four quarters. */
export interface Firm {
  readonly id: string;
  /** Its name today, and the short one of every label. */
  readonly name: string;
  readonly short: string;
  /** Company, Partnership, Individual or Other, as the firm declared it: not its legal form. */
  readonly type: string;
  /** The directors or partners it lists today: not its lobbyists, and 0 for most individuals. */
  readonly officers: number;
  /** Those of them whose role says partner, however it is spelt. */
  readonly partners: number;
  /** Distinct client names on its returns for the last four quarters; 0 if they are all nil. */
  readonly names: number;
  /** How many of the last four quarters it has a return for. */
  readonly quarters: number;
  /** Its returns in all years, and how many of them are nil. */
  readonly returns: number;
  readonly nil: number;
  /** Years from the day it registered to the day the register was read. */
  readonly years: number;
}

/** The firms that list a number of officers within a range, and the middle one's client names. */
export interface Band {
  readonly from: number;
  /** The most officers in it; none for the last band. */
  readonly to: number | undefined;
  /** "1", "4 to 5", "100 or more". */
  readonly label: string;
  readonly firms: number;
  /** The median of `names` over its firms, those at zero among them. */
  readonly median: number;
  /** Under `FEW` firms: too few for the median to say much. */
  readonly few: boolean;
}

/** Returns filed and how many of them nil. */
export interface Filed {
  readonly returns: number;
  readonly nil: number;
}

export interface OfficersVsClients {
  /** Most officers first, then most client names. */
  readonly firms: readonly Firm[];
  /** The same firms, those with the same two counts together: they share a place on the chart. */
  readonly cells: readonly (readonly Firm[])[];
  readonly bands: readonly Band[];
  /** Every officer listed on the register, those of firms that are not plotted too. */
  readonly officers: number;
  /** The firms that list `MANY` officers or more: the box. */
  readonly boxed: {
    readonly firms: readonly Firm[];
    readonly officers: number;
    /** The distinct client names on their last four returns, between them. */
    readonly names: number;
    /** How many of them named none. */
    readonly none: number;
    /** The one that named the most. */
    readonly top: Firm | undefined;
    /** Whether every officer of every one of them is entered as a partner. */
    readonly partners: boolean;
  };
  /** The longest list of officers among the firms whose every return, in all years, is nil. */
  readonly notable: Firm | undefined;
  /** The firm with the most client names. */
  readonly most: Firm | undefined;
  /** Firms with no client name on the last four returns, and those of them with all four returns. */
  readonly none: { readonly firms: number; readonly allFour: number };
  /** Firms with a return for each of the four quarters. */
  readonly allFour: number;
  /** Firms that list no officer. */
  readonly noOfficer: number;
  /** The rank correlation of officers and client names, over all firms and over those under `MANY`. */
  readonly correlation: { readonly all: number; readonly under: number; readonly firms: number };
  /** Median years since registering, of firms that list one officer and of those that list four or more. */
  readonly years: { readonly one: number; readonly fourOrMore: number };
  /** Returns of all years: the boxed firms' and every other firm's in the data, plotted or not. */
  readonly filed: { readonly boxed: Filed; readonly rest: Filed };
}

/** The bands of officers the medians are taken over: `from`, each running to the next. */
const BANDS = [1, 2, 3, 4, 6, 16, MANY] as const;

/** `rows` by `key`, each group in the order its rows came. */
const groupBy = <T>(rows: readonly T[], key: (row: T) => string): Map<string, T[]> => {
  const groups = new Map<string, T[]>();
  for (const row of rows) groups.set(key(row), [...(groups.get(key(row)) ?? []), row]);
  return groups;
};

const median = (values: readonly number[]): number => {
  const sorted = values.toSorted((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? (sorted[mid] ?? 0)
    : ((sorted[mid - 1] ?? 0) + (sorted[mid] ?? 0)) / 2;
};

/** Spearman's rank correlation: Pearson's of the two lists of ranks, ties sharing their mean rank. */
const rankCorrelation = (pairs: readonly (readonly [number, number])[]): number => {
  const ranks = (values: readonly number[]): number[] => {
    const order = values.map((value, at) => ({ value, at })).toSorted((a, b) => a.value - b.value);
    const out = values.map(() => 0);
    for (let i = 0; i < order.length;) {
      let j = i;
      while (j < order.length && order[j]?.value === order[i]?.value) j += 1;
      for (const { at } of order.slice(i, j)) out[at] = (i + j + 1) / 2;
      i = j;
    }
    return out;
  };
  const a = ranks(pairs.map(([v]) => v));
  const b = ranks(pairs.map(([, v]) => v));
  const mean = (pairs.length + 1) / 2;
  const sum = (f: (i: number) => number): number => pairs.reduce((total, _, i) => total + f(i), 0);
  const da = (i: number): number => (a[i] ?? mean) - mean;
  const db = (i: number): number => (b[i] ?? mean) - mean;
  return sum((i) => da(i) * db(i)) / Math.sqrt(sum((i) => da(i) ** 2) * sum((i) => db(i) ** 2));
};

/**
 * Every firm with a return for the last four quarters: the officers it lists today against the
 * client names on those returns, so both counts describe the same year. `officers` has no date and
 * no id of a person: it is the list as the register showed it on the day it was read.
 */
export const loadOfficersVsClients = once(async (): Promise<OfficersVsClients> => {
  const [profiles, returns, listed, pairs] = await Promise.all([
    loadFirms(),
    loadReturns(),
    read<{ firm: Utf8; officers: Int32; partners: Int32 }>(
      `select registrant_id as firm, count(*)::int as officers,
  count(*) filter (where officer_role ilike '%par%ner%')::int as partners
from ${TABLE.officers} group by all`,
      "officers",
    ),
    // A firm and a client name on any of its returns for the four quarters, once each.
    read<{ firm: Utf8; name: Utf8 }>(
      `select distinct registrant_id as firm, client_name as name
from ${TABLE.return_clients} where ${IN_LATEST_FOUR}`,
      "client names on the last four returns",
    ),
  ]);
  const officers = new Map(listed.map((row) => [row.firm, row]));
  const names = groupBy(pairs, (pair) => pair.firm);
  const latest: ReadonlySet<number> = new Set(LATEST_FOUR);
  const firms = [...groupBy(returns, (r) => r.firm)]
    .flatMap(([id, own]): Firm[] => {
      const quarters = new Set(own.filter((r) => latest.has(r.quarter)).map((r) => r.quarter));
      const profile = profiles.get(id);
      if (quarters.size === 0 || profile === undefined) return [];
      return [
        {
          id,
          name: profile.name,
          short: profile.short,
          type: profile.type,
          officers: officers.get(id)?.officers ?? 0,
          partners: officers.get(id)?.partners ?? 0,
          names: names.get(id)?.length ?? 0,
          quarters: quarters.size,
          returns: own.length,
          nil: own.filter((r) => r.outcome === "nil").length,
          years: (CRAWL_DAY - (profile.registered ?? CRAWL_DAY)) / 365.25,
        },
      ];
    })
    .toSorted(
      (a, b) => b.officers - a.officers || b.names - a.names || a.name.localeCompare(b.name),
    );
  if (firms.length === 0) throw new Error("No firm with a return for the last four quarters");

  const bands = BANDS.map((from, i): Band => {
    const next = BANDS[i + 1];
    const to = next === undefined ? undefined : next - 1;
    const inside = firms.filter(
      (f) => f.officers >= from && (to === undefined || f.officers <= to),
    );
    return {
      from,
      to,
      label:
        to === undefined
          ? `${String(from)} or more`
          : to === from
            ? String(from)
            : `${String(from)} to ${String(to)}`,
      firms: inside.length,
      median: median(inside.map((f) => f.names)),
      few: inside.length < FEW,
    };
  });

  const boxed = firms.filter((f) => f.officers >= MANY);
  const boxedIds = new Set(boxed.map((f) => f.id));
  const filed = (rows: readonly { readonly outcome: string }[]): Filed => ({
    returns: rows.length,
    nil: rows.filter((r) => r.outcome === "nil").length,
  });
  const none = firms.filter((f) => f.names === 0);
  const under = firms.filter((f) => f.officers < MANY);
  return {
    firms,
    cells: [...groupBy(firms, (f) => `${String(f.officers)}:${String(f.names)}`).values()],
    bands,
    officers: listed.reduce((sum, row) => sum + row.officers, 0),
    boxed: {
      firms: boxed,
      officers: boxed.reduce((sum, f) => sum + f.officers, 0),
      names: new Set(pairs.filter((pair) => boxedIds.has(pair.firm)).map((pair) => pair.name)).size,
      none: boxed.filter((f) => f.names === 0).length,
      top: boxed.toSorted((a, b) => b.names - a.names)[0],
      partners: boxed.every((f) => f.partners === f.officers),
    },
    notable: firms.find((f) => f.nil === f.returns),
    most: firms.toSorted((a, b) => b.names - a.names)[0],
    none: { firms: none.length, allFour: none.filter((f) => f.quarters === 4).length },
    allFour: firms.filter((f) => f.quarters === 4).length,
    noOfficer: firms.filter((f) => f.officers === 0).length,
    correlation: {
      all: rankCorrelation(firms.map((f) => [f.officers, f.names])),
      under: rankCorrelation(under.map((f) => [f.officers, f.names])),
      firms: under.length,
    },
    years: {
      one: median(firms.filter((f) => f.officers === 1).map((f) => f.years)),
      fourOrMore: median(firms.filter((f) => f.officers >= 4).map((f) => f.years)),
    },
    filed: {
      boxed: filed(returns.filter((r) => boxedIds.has(r.firm))),
      rest: filed(returns.filter((r) => !boxedIds.has(r.firm))),
    },
  };
});
