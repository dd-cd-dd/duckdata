import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, countryName, groupBy, loadAsOf, once, read } from "../data";

// Every LEI by the quarter it was issued in and by its status today, for the world and for each
// jurisdiction with over 100,000. The status is that of the snapshot, not a history: an LEI that
// lapsed and was renewed since counts as current.

/** A jurisdiction has a row of its own with more LEIs than this. */
export const LARGE = 100_000;
const FIRST_YEAR = 2012;

/** 0 is the first quarter of 2012, 23 the last of 2017. */
export const quarterYear = (quarter: number): number => FIRST_YEAR + Math.floor(quarter / 4);
/** "Q4 2017". */
export const formatQuarter = (quarter: number): string =>
  `Q${String((quarter % 4) + 1)} ${String(quarterYear(quarter))}`;
/** Where a day falls on the axis of quarters, to a day or two: "2018-01-03" is 24.02. */
export function quarterAt(day: string): number {
  const date = new Date(day);
  const months = date.getUTCMonth() + (date.getUTCDate() - 1) / 31;
  return (date.getUTCFullYear() - FIRST_YEAR) * 4 + months / 3;
}

/**
 * The rule the title names, typed in from
 * https://www.esma.europa.eu/press-news/esma-news/esma-issues-statement-lei-implementation-under-mifid-ii.
 */
export const MIFID = {
  at: quarterAt("2018-01-03"),
  label: "MiFID II, 3 January 2018",
  short: "MiFID II",
  says: "MiFID II applied from 3 January 2018",
} as const;

/**
 * Two dates of EU rules, typed in, each drawn as a line through every row. The first is from
 * https://cssf.lu/wp-content/uploads/CP1411__EMIR_reporting_obligation_120214.pdf, and that the
 * reports name counterparties by LEI from
 * https://www.fsma.be/en/news/esma-has-clarified-use-legal-entity-identifiers-lei.
 */
export const RULES = [
  {
    at: quarterAt("2014-02-12"),
    label: "EU derivatives reporting, 12 February 2014",
    short: "EMIR",
    says: "EMIR: EU derivatives reporting began on 12 February 2014",
  },
  MIFID,
] as const;

/**
 * What stands beside the busiest quarter of three jurisdictions whose waves were not the EU's, typed
 * in and shown only while that quarter is still the busiest. Timing is all that links them.
 * US: https://www.cftc.gov/PressRoom/PressReleases/6563-13 (10 April 2013, for financial
 * counterparties that are not swap dealers). India:
 * https://rbi.org.in/Scripts/NotificationUser.aspx?Id=12301 (the last of three
 * steps: borrowers of 5 crore rupees or more, 10 crore having been the bar a year before).
 * China's goal: https://www.gleif.org/en/newsroom/blog/number-2-in-the-lei-lightbulb-blog-series-spotlight-on-china-a-nation-advancing-lei-usage-through-policy-and-innovation;
 * the day it was met is by issue date in the entities.
 */
export const NOTES = [
  { country: "US", quarter: 5, text: ["Swap reporting widens, 10 April 2013"] },
  {
    country: "CN",
    quarter: 43,
    text: ["100,000th LEI on 28 October 2022;", "the goal was the end of that year"],
  },
  {
    country: "IN",
    quarter: 53,
    text: ["Borrowers of 50m rupees or more", "need an LEI by 30 April 2025"],
  },
] as const;

/** LEIs by what their registration says today; the three add up to `issued`. */
export interface Fate {
  readonly issued: number;
  /** ISSUED, and the few PENDING_TRANSFER and PENDING_ARCHIVAL. */
  readonly current: number;
  /** LAPSED: not renewed when due, whatever became of the entity. */
  readonly lapsed: number;
  /** RETIRED, DUPLICATE and ANNULLED. */
  readonly ended: number;
}
interface Quarter extends Fate {
  readonly quarter: number;
}
export interface Row {
  /** An ISO 3166-1 code, or "" for the world. */
  readonly country: string;
  readonly name: string;
  readonly total: Fate;
  /** Those issued a year or more before the snapshot: hardly any later one has come due for renewal. */
  readonly due: Fate;
  /** One for every quarter from the first of 2012 to the snapshot's, those with none issued among them. */
  readonly quarters: readonly Quarter[];
  readonly peak: Quarter;
}
export interface Growth {
  readonly world: Row;
  /** By busiest quarter, the larger first where they share one. */
  readonly countries: readonly Row[];
  /** The first quarter whose LEIs are not counted as due: "Q1 2026". */
  readonly undue: string;
  /** The snapshot's day: "2026-12-30". */
  readonly asOf: string;
}

const sum = (parts: readonly Fate[]): Fate => {
  const of = (key: keyof Fate): number => parts.reduce((n, part) => n + part[key], 0);
  return { issued: of("issued"), current: of("current"), lapsed: of("lapsed"), ended: of("ended") };
};

export const loadGrowth = once(async (): Promise<Growth> => {
  const [rows, asOf] = await Promise.all([
    read<{
      country: Utf8;
      quarter: Int32;
      issued: Int32;
      current: Int32;
      lapsed: Int32;
      ended: Int32;
    }>(
      // make_timestamp: the quarter in UTC whatever the session's time zone.
      `select coalesce(legal_jurisdiction_country, '') as country,
  datediff('quarter', timestamp '${String(FIRST_YEAR)}-01-01',
    make_timestamp(epoch_us(initial_registration_at)))::int as quarter,
  count(*)::int as issued,
  (count(*) filter (registration_status = 'LAPSED'))::int as lapsed,
  (count(*) filter (registration_status in ('RETIRED', 'DUPLICATE', 'ANNULLED')))::int as ended,
  issued - lapsed - ended as current
from ${TABLE.entities}
group by all`,
      "LEIs by quarter",
    ),
    loadAsOf(),
  ]);

  const columns = Math.max(...rows.map((r) => r.quarter)) + 1;
  const undue = Math.round(quarterAt(asOf)) - 4;
  const rowOf = (country: string, name: string, own: typeof rows): Row => {
    const issued = groupBy(own, (r) => r.quarter);
    const quarters = Array.from({ length: columns }, (_, quarter): Quarter => ({
      ...sum(issued.get(quarter) ?? []),
      quarter,
    }));
    return {
      country,
      name,
      total: sum(own),
      due: sum(own.filter((r) => r.quarter < undue)),
      quarters,
      peak: quarters.reduce((a, b) => (b.issued > a.issued ? b : a)),
    };
  };
  return {
    world: rowOf("", "World", rows),
    countries: [...groupBy(rows, (r) => r.country)]
      .filter(([, own]) => sum(own).issued > LARGE)
      .map(([code, own]) => rowOf(code, countryName(code), own))
      .toSorted((a, b) => a.peak.quarter - b.peak.quarter || b.total.issued - a.total.issued),
    undue: formatQuarter(undue),
    asOf,
  };
});
