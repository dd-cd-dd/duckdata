import type { Float64, Utf8 } from "apache-arrow";
import { palette } from "../../../palette";
import { formatCount, shortRelease } from "../format";
import { scan } from "../scan";

/** FRED's `frequency_short`: how far apart a series' dates are. */
export type Frequency = "D" | "W" | "M" | "Q" | "A";
/** The bands of `series.publication_periodicity` a series with a cadence can take. */
type Cadence =
  | "daily"
  | "weekly"
  | "biweekly"
  | "monthly"
  | "quarterly"
  | "semiannual"
  | "annual"
  | "multiyear";

/** Each frequency, shortest period first, in even steps of the ramp, with its period and its words. */
export const FREQUENCIES: readonly {
  readonly id: Frequency;
  readonly label: string;
  readonly period: string;
  readonly days: number;
  readonly color: string;
}[] = [
  { id: "D", label: "Daily", period: "day", days: 1, color: palette.sequential.continuous(3.6) },
  { id: "W", label: "Weekly", period: "week", days: 7, color: palette.sequential.continuous(5.2) },
  {
    id: "M",
    label: "Monthly",
    period: "month",
    days: 365.25 / 12,
    color: palette.sequential.continuous(6.8),
  },
  {
    id: "Q",
    label: "Quarterly",
    period: "quarter",
    days: 365.25 / 4,
    color: palette.sequential.continuous(8.4),
  },
  {
    id: "A",
    label: "Annual",
    period: "year",
    days: 365.25,
    color: palette.sequential.continuous(10),
  },
];

const CADENCES: readonly Cadence[] = [
  "daily",
  "weekly",
  "biweekly",
  "monthly",
  "quarterly",
  "semiannual",
  "annual",
  "multiyear",
];

/** The series of one current release, of one frequency, published at one cadence. */
export interface Group {
  readonly key: string;
  readonly release: string;
  /** The release name short enough for a label. */
  readonly short: string;
  readonly frequency: (typeof FREQUENCIES)[number];
  readonly cadence: Cadence;
  readonly series: number;
  /** Median over the series of each one's median days from a period's last day to its first figure. */
  readonly lag: number;
  /** Median over the series of each one's median days between its last 13 publications. */
  readonly gap: number;
  /** Publications per period of the stated frequency: the period's length over `gap`. */
  readonly perPeriod: number;
  /** The group's most viewed series. */
  readonly example: { readonly id: string; readonly title: string };
}

export interface Timing {
  /** Largest first. */
  readonly groups: readonly Group[];
  /** Series in the groups. */
  readonly series: number;
  /** Series with too few publications to time: none at all, or fewer than two. */
  readonly untimed: number;
}

/** A cadence band as words after "published". */
export const CADENCE_WORDS: Readonly<Record<Cadence, string>> = {
  daily: "daily",
  weekly: "weekly",
  biweekly: "every two weeks",
  monthly: "monthly",
  quarterly: "quarterly",
  semiannual: "twice a year",
  annual: "once a year",
  multiyear: "less than once a year",
};

const isCadence = (s: string): s is Cadence => CADENCES.some((c) => c === s);

/**
 * When each series' figures arrive and how often it is republished, grouped by release, frequency
 * and cadence. Reads `series_id`, `date`, `dd_as_at_date` and `as_at_basis` of `observations`
 * (the same 7 MB the vintage map reads, so `scan` serves it from the file cache; never `value`),
 * one row per (series, publication) in SQL: a publication is a new-period one when its newest
 * date is later than every earlier publication's, and its lag is the days from that period's last
 * day. Only ALFRED vintages count as publications: a series'
 * first vintage is the day ALFRED began tracking it, not a publication.
 */
export async function loadTiming(): Promise<Timing> {
  const rows = await scan<{
    frequency: Utf8;
    release: Utf8;
    cadence: Utf8;
    series: Float64;
    lag: Float64;
    gap: Float64;
    example_id: Utf8;
    example_title: Utf8;
    untimed: Float64;
  }>(`with pubs as (
  select series_id, dd_as_at_date::date as v, max(date) as newest,
    bool_and(as_at_basis = 'vintage') as real
  from lake.data.fred.series.observations
  where as_at_basis <> 'last_modified'
  group by all
), runs as (
  select *,
    max(newest) over (w rows between unbounded preceding and 1 preceding) as before,
    case when real and lag(real) over w then v - lag(v) over w end as gap,
    row_number() over (partition by series_id order by v desc) as k
  from pubs
  window w as (partition by series_id order by v)
), per as (
  select s.series_id, s.title, s.popularity, s.frequency_short, s.publication_periodicity,
    median(x.v - case s.frequency_short
      when 'M' then (x.newest + interval 1 month - interval 1 day)::date
      when 'Q' then (x.newest + interval 3 month - interval 1 day)::date
      when 'A' then (x.newest + interval 1 year - interval 1 day)::date
      else x.newest end) filter (where x.real and x.newest > x.before) as lag,
    quantile_disc(x.gap, 0.5) filter (where x.k <= 12) as gap
  from runs x join lake.data.fred.series.series s using (series_id)
  group by all
)
select p.frequency_short as frequency, r.release_name as release,
  p.publication_periodicity as cadence,
  count(*)::double as series,
  median(p.lag)::double as lag,
  median(p.gap)::double as gap,
  arg_max(p.series_id, p.popularity) as example_id,
  arg_max(p.title, p.popularity) as example_title,
  ((select count(*) from lake.data.fred.series.series) - sum(count(*)) over ())::double as untimed
from per p join lake.data.fred.series._releases r on r.series_id = p.series_id and r.current
where p.lag is not null and p.gap is not null and p.gap > 0
group by all
order by series desc`);
  if (rows.length === 0) throw new Error("No series in lake.data.fred.series has two publications");
  const groups = rows.flatMap((r): Group[] => {
    const frequency = FREQUENCIES.find((f) => f.id === r.frequency);
    if (frequency === undefined || !isCadence(r.cadence)) return [];
    return [
      {
        key: `${r.release}|${r.frequency}|${r.cadence}`,
        release: r.release,
        short: shortRelease(r.release),
        frequency,
        cadence: r.cadence,
        series: r.series,
        lag: r.lag,
        gap: r.gap,
        perPeriod: frequency.days / r.gap,
        example: { id: r.example_id, title: r.example_title },
      },
    ];
  });
  return {
    groups,
    series: groups.reduce((n, g) => n + g.series, 0),
    untimed: rows[0]?.untimed ?? 0,
  };
}

/** "the same day", "1 day", "70 days", "56 days before" relative to the period's end. */
export function formatLag(days: number): string {
  const d = Math.round(Math.abs(days));
  if (d === 0) return "the day the period ends";
  const span = d === 1 ? "1 day" : `${formatCount(d)} days`;
  return days < 0 ? `${span} before the period ends` : `${span} after the period ends`;
}

/** "every day", "every 7 days", "every 91 days". */
export const formatGap = (days: number): string =>
  Math.round(days) <= 1 ? "every day" : `every ${formatCount(Math.round(days))} days`;

/** "4.0 times a year", "once a quarter", "once every 7 days" for a daily series. */
export function formatPerPeriod(perPeriod: number, period: string): string {
  if (perPeriod >= 1.25) return `${perPeriod.toFixed(1)} times a ${period}`;
  if (perPeriod >= 0.8) return `once a ${period}`;
  const every = 1 / perPeriod;
  return `once every ${every.toFixed(every < 10 ? 1 : 0)} ${period}s`;
}
