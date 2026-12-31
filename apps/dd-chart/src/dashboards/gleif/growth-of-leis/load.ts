import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, countryName, once, read } from "../data";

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
/** Where a day, as a UTC time, falls on the axis of quarters: 3 January 2018 is 24.02. */
export function quarterAt(time: number): number {
  const date = new Date(time);
  const [year, q] = [date.getUTCFullYear(), Math.floor(date.getUTCMonth() / 3)];
  const start = Date.UTC(year, q * 3, 1);
  return (year - FIRST_YEAR) * 4 + q + (time - start) / (Date.UTC(year, (q + 1) * 3, 1) - start);
}
const dayFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });
/** "3 January 2018", of a UTC time. */
export const formatDay = (time: number): string => dayFormat.format(time);

/**
 * The rule the title names, typed in from
 * https://www.esma.europa.eu/press-news/esma-news/esma-issues-statement-lei-implementation-under-mifid-ii.
 */
export const MIFID = {
  day: Date.UTC(2018, 0, 3),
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
    day: Date.UTC(2014, 1, 12),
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
 * China's goal: https://www.gleif.org/en/newsroom/blog/number-2-in-the-lei-lightbulb-blog-series-spotlight-on-china-a-nation-advancing-lei-usage-through-policy-and-innovation
 */
export const NOTES = [
  {
    country: "US",
    quarter: 5,
    text: ["Swap reporting widens, 10 April 2013"],
    says: "US swap reporting widened on 10 April 2013",
  },
  {
    country: "CN",
    quarter: 43,
    text: ["The goal: 100,000 LEIs", "by the end of 2022"],
    says: "China's goal was 100,000 LEIs by the end of 2022",
  },
  {
    country: "IN",
    quarter: 53,
    text: ["Borrowers of 50m rupees or more", "need an LEI by 30 April 2025"],
    says: "Borrowers of 50m rupees or more needed an LEI by 30 April 2025",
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
export interface Quarter extends Fate {
  readonly quarter: number;
}
export interface Row {
  /** An ISO 3166-1 code, or "" for the world. */
  readonly country: string;
  readonly name: string;
  readonly total: Fate;
  /** Those issued before the snapshot's year: hardly any of the later ones has come due for renewal. */
  readonly due: Fate;
  /** One for every quarter from the first to the last, in order, those with none issued among them. */
  readonly quarters: readonly Quarter[];
  readonly peak: Quarter;
}
export interface Growth {
  readonly world: Row;
  /** By busiest quarter, the larger first where they share one. */
  readonly countries: readonly Row[];
  /** Quarters on the axis: from the start of 2012 to the end of the snapshot's year. */
  readonly span: number;
  /** The snapshot's year, whose LEIs have hardly come due, and the day of the latest LEI. */
  readonly year: number;
  readonly asOf: string;
  /** The UK's LEIs of the world's busiest quarter whose legal form has the word trust. */
  readonly trusts: { readonly issued: number; readonly lapsed: number };
  /** China's 100,000th LEI by issue date ("" while there are fewer), and what came that day and in later years. */
  readonly china: { readonly day: string; readonly that_day: number; readonly later: number };
}

const NONE: Fate = { issued: 0, current: 0, lapsed: 0, ended: 0 };
const add = (a: Fate, b: Fate): Fate => ({
  issued: a.issued + b.issued,
  current: a.current + b.current,
  lapsed: a.lapsed + b.lapsed,
  ended: a.ended + b.ended,
});

/** The issue time in UTC whatever the session's time zone, which year() of a timestamptz is not. */
const ISSUED_AT = "make_timestamp(epoch_us(initial_registration_at))";
const QUARTER = `((year(${ISSUED_AT}) - ${String(FIRST_YEAR)}) * 4 + quarter(${ISSUED_AT}) - 1)::int`;

export const loadGrowth = once(async (): Promise<Growth> => {
  const [rows, trusts, china] = await Promise.all([
    // A jurisdiction without a row of its own is folded into "", which only the world counts.
    read<{
      country: Utf8;
      quarter: Int32;
      issued: Int32;
      current: Int32;
      lapsed: Int32;
      ended: Int32;
      latest: Utf8;
    }>(
      `with by_country as (
  select coalesce(legal_jurisdiction_country, '') as code, ${QUARTER} as quarter,
    count(*) as issued,
    count(*) filter (registration_status = 'LAPSED') as lapsed,
    count(*) filter (registration_status in ('RETIRED', 'DUPLICATE', 'ANNULLED')) as ended,
    max(${ISSUED_AT}) as latest
  from ${TABLE.entities}
  group by all
), sized as (
  select *, sum(issued) over (partition by code) > ${String(LARGE)} as large from by_country
)
select case when large then code else '' end as country, quarter, sum(issued)::int as issued,
  sum(issued - lapsed - ended)::int as current, sum(lapsed)::int as lapsed, sum(ended)::int as ended,
  strftime(max(latest), '%Y-%m-%d') as latest
from sized
group by all
order by quarter`,
      "LEIs by quarter",
    ),
    read<{ quarter: Int32; issued: Int32; lapsed: Int32 }>(
      `select ${QUARTER} as quarter, count(*)::int as issued,
  (count(*) filter (registration_status = 'LAPSED'))::int as lapsed
from ${TABLE.entities}
where legal_jurisdiction_country = 'GB' and legal_form_text ilike '%trust%'
group by all`,
      "UK trusts",
    ),
    read<{ day: Utf8; that_day: Int32; later: Int32 }>(
      `with numbered as (
  select ${ISSUED_AT}::date as day, row_number() over (order by initial_registration_at) as n
  from ${TABLE.entities}
  where legal_jurisdiction_country = 'CN'
), reached as (
  select max(day) filter (n = 100000) as day from numbered
)
select coalesce(strftime(any_value(reached.day), '%Y-%m-%d'), '') as day,
  (count(*) filter (numbered.day = reached.day))::int as that_day,
  (count(*) filter (year(numbered.day) > year(reached.day)))::int as later
from numbered, reached`,
      "LEIs of China",
    ),
  ]);

  const first = Math.min(...rows.map((r) => r.quarter));
  const last = Math.max(...rows.map((r) => r.quarter));
  const year = quarterYear(last);
  const rowOf = (country: string, name: string, own: typeof rows): Row => {
    const quarters = Array.from({ length: last - first + 1 }, (_, i): Quarter => ({
      ...own.filter((r) => r.quarter === first + i).reduce<Fate>(add, NONE),
      quarter: first + i,
    }));
    return {
      country,
      name,
      total: quarters.reduce<Fate>(add, NONE),
      due: quarters.filter((q) => quarterYear(q.quarter) < year).reduce<Fate>(add, NONE),
      quarters,
      peak: quarters.reduce<Quarter>((a, b) => (b.issued > a.issued ? b : a), {
        ...NONE,
        quarter: first,
      }),
    };
  };
  const world = rowOf("", "World", rows);
  const wave = trusts.find((t) => t.quarter === world.peak.quarter);
  const [reached] = china;
  return {
    world,
    countries: [...new Set(rows.map((r) => r.country))]
      .filter((code) => code !== "")
      .map((code) =>
        rowOf(
          code,
          countryName(code),
          rows.filter((r) => r.country === code),
        ),
      )
      .toSorted((a, b) => a.peak.quarter - b.peak.quarter || b.total.issued - a.total.issued),
    span: (year - FIRST_YEAR + 1) * 4,
    year,
    asOf: formatDay(
      Date.parse(rows.map((r) => r.latest).reduce((a, b) => (a > b ? a : b), "2012-01-01")),
    ),
    trusts: { issued: wave?.issued ?? 0, lapsed: wave?.lapsed ?? 0 },
    china: {
      day: reached === undefined || reached.day === "" ? "" : formatDay(Date.parse(reached.day)),
      that_day: reached?.that_day ?? 0,
      later: reached?.later ?? 0,
    },
  };
});
