import type { Int32, Utf8 } from "apache-arrow";
import {
  NO_DAY,
  TABLE,
  dayOf,
  dayOrNone,
  daySql,
  quarterDate,
  quarterOf,
  quarterStart,
  read,
} from "../data";

/**
 * January to March 2025: the first quarter to end after the earliest leaving day any profile gives
 * (13 February 2025), so the first whose filers can be followed to a leaving day or to the crawl.
 */
export const QUARTER = quarterOf(2025, 1);
/** The day after the quarter: a firm registered from then on filed for the quarter before it joined. */
export const AFTER = quarterStart(QUARTER + 1);

/** What a firm filed for the quarter, by the client names on its return, fewest first. */
export const BANDS = [
  { key: "nil", label: "Nil return", long: "nil return", from: 0, to: 0 },
  { key: "one", label: "One client", long: "one client", from: 1, to: 1 },
  { key: "few", label: "Two to five", long: "two to five clients", from: 2, to: 5 },
  { key: "many", label: "Six or more", long: "six or more clients", from: 6, to: Infinity },
] as const;
export type BandKey = (typeof BANDS)[number]["key"];

/**
 * The firms shown: all, or one side of the wave of joiners of the election year. Newer firms both
 * name fewer clients and leave more often, so each side is read on its own.
 */
export const COHORTS = {
  all: { label: "all", has: () => true },
  since2024: { label: "registered since 2024", has: (firm) => firm.registered >= NEWER },
  before2024: { label: "registered before 2024", has: (firm) => firm.registered < NEWER },
} as const satisfies Readonly<
  Record<string, { label: string; has: (firm: Pick<Firm, "registered">) => boolean }>
>;
export type Cohort = keyof typeof COHORTS;
export const COHORT_KEYS: readonly Cohort[] = ["all", "since2024", "before2024"];
const NEWER = dayOf(2024, 1, 1);

/** A firm with a return for the quarter. */
export interface Firm {
  readonly id: string;
  /** The name on the register today. */
  readonly name: string;
  /** Client names on its return for the quarter; 0 is a nil return. */
  readonly clients: number;
  /** `registered_since`, in days since 1970-01-01; some firms that left and rejoined keep the first. */
  readonly registered: number;
  /** The Registrar's day for its leaving the register, if that had come by the crawl. */
  readonly ceased: number | undefined;
  /** The Registrar's remarks on the entry, on one line; "" for none. */
  readonly note: string;
  /**
   * For a leaver whose company number is on a later entry that is on the register now: the day that
   * entry registered and its name. The firm left and is back, as a new entry.
   */
  readonly back: { readonly on: number; readonly name: string } | undefined;
}

/**
 * The reasons for leaving that a Registrar's remark can give, and how each is told. Most leavers
 * carry no remark at all.
 */
export const REASONS = [
  { one: "a merger", many: "mergers", told: /merg/i },
  { one: "a closure", many: "closures", told: /shut|clos(ed|ing|ure)|dissol|liquidat|wound up/i },
] as const;
/** A remark that the firm had left and rejoined before: such a firm can keep its first registration day. */
export const REJOINED_BEFORE = /rejoin/i;

/** The firms of one column of squares. */
export interface Band {
  readonly key: BandKey;
  readonly label: string;
  readonly long: string;
  /** In the order the squares stack: leavers by ceasing day, then the rest by clients named and name. */
  readonly firms: readonly Firm[];
  /** How many had left by the crawl: the first so many of `firms`. */
  readonly left: number;
  /** How many of those left on the commonest ceasing day. */
  readonly onCommonest: number;
}

export interface Leaving {
  readonly quarter: number;
  /** The day of the crawl: a firm with no ceasing day by then was still registered. */
  readonly crawled: number;
  /** The ceasing day more leavers share than any other, a new year's day. */
  readonly commonest: number;
  /** The four bands, for all the firms and for each side of 2024. */
  readonly cohorts: Readonly<Record<Cohort, readonly Band[]>>;
  /**
   * Entries that had ceased by the crawl but show no return for the quarter, so leavers the chart
   * cannot place, and how many of them registered only after the quarter.
   */
  readonly unplaced: { readonly firms: number; readonly joinedLater: number };
}

export const firmsOf = (bands: readonly Band[]): number =>
  bands.reduce((sum, band) => sum + band.firms.length, 0);
export const leftOf = (bands: readonly Band[]): number =>
  bands.reduce((sum, band) => sum + band.left, 0);
export const leaversOf = (bands: readonly Band[]): Firm[] =>
  bands.flatMap((band) => band.firms.slice(0, band.left));

/**
 * Every firm with a return for the quarter and what its register entry says now. `returns` holds
 * only entries with a profile, so each has a registration day; no firm shows this quarter twice.
 */
export async function loadLeaving(): Promise<Leaving> {
  const rows = await read<{
    id: Utf8;
    name: Utf8;
    clients: Int32;
    registered: Int32;
    ceased: Int32;
    notes: Utf8;
    back_on: Int32;
    back_as: Utf8;
    crawled: Int32;
    unplaced: Int32;
    unplaced_later: Int32;
  }>(
    `with filed as (
  select registrant_id, max(clients_named)::int as clients
  from ${TABLE.returns}
  where quarter_start = ${quarterDate(QUARTER)}
  group by registrant_id
)
select g.registrant_id as id, g.registrant_name as name, f.clients,
  ${daySql("g.registered_since")} as registered,
  coalesce(${daySql("g.ceased_on")}, ${String(NO_DAY)}) as ceased,
  coalesce(g.notes, '') as notes,
  coalesce(${daySql("b.back_on")}, ${String(NO_DAY)}) as back_on,
  coalesce(b.back_as, '') as back_as,
  ${daySql("g.dd_effective_date")} as crawled,
  u.unplaced, u.unplaced_later
from filed as f
inner join ${TABLE.registrants} as g using (registrant_id)
left join (
  select gone.registrant_id, min(again.registered_since) as back_on,
    arg_min(again.registrant_name, again.registered_since) as back_as
  from ${TABLE.registrants} as gone
  inner join ${TABLE.registrants} as again
    on again.company_number = gone.company_number and again.registrant_id <> gone.registrant_id
  where again.status = 'current' and again.registered_since > gone.ceased_on
  group by gone.registrant_id
) as b using (registrant_id)
cross join (
  select count(*)::int as unplaced,
    count(*) filter (where registered_since >= ${quarterDate(QUARTER + 1)})::int as unplaced_later
  from ${TABLE.registrants}
  where status = 'ceased' and ceased_on <= dd_effective_date
    and registrant_id not in (select registrant_id from filed)
) as u
where g.registered_since is not null
order by g.ceased_on nulls last, f.clients, g.registrant_name`,
    "returns for January to March 2025",
  );
  const crawled = Math.max(...rows.map((r) => r.crawled));
  const firms = rows.map((r): Firm => {
    const [ceased, backOn] = [dayOrNone(r.ceased), dayOrNone(r.back_on)];
    const left = ceased !== undefined && ceased <= crawled;
    return {
      id: r.id,
      name: r.name,
      clients: r.clients,
      registered: r.registered,
      // One entry of the register ceases on a day still ahead: until then it has not left.
      ceased: left ? ceased : undefined,
      note: r.notes
        .split(/\n+/)
        .map((line) => line.trim().replace(/[.;]$/, ""))
        .filter((line) => line !== "")
        .join("; "),
      back: left && backOn !== undefined ? { on: backOn, name: r.back_as } : undefined,
    };
  });
  const leavers = firms.flatMap((f) => (f.ceased === undefined ? [] : [f.ceased]));
  const tally = new Map<number, number>();
  for (const day of leavers) tally.set(day, (tally.get(day) ?? 0) + 1);
  const commonest = [...tally].reduce(
    (best, [day, n]) => (n > best[1] ? [day, n] : best),
    [NO_DAY, 0],
  )[0];
  // The rows come leavers first, so a filter keeps the order the squares stack in.
  const bandsOf = (cohort: Cohort): Band[] =>
    BANDS.map(({ key, label, long, from, to }) => {
      const mine = firms.filter(
        (f) => f.clients >= from && f.clients <= to && COHORTS[cohort].has(f),
      );
      return {
        key,
        label,
        long,
        firms: mine,
        left: mine.filter((f) => f.ceased !== undefined).length,
        onCommonest: mine.filter((f) => f.ceased === commonest).length,
      };
    });
  return {
    quarter: QUARTER,
    crawled,
    commonest,
    cohorts: {
      all: bandsOf("all"),
      since2024: bandsOf("since2024"),
      before2024: bandsOf("before2024"),
    },
    unplaced: { firms: rows[0]?.unplaced ?? 0, joinedLater: rows[0]?.unplaced_later ?? 0 },
  };
}
