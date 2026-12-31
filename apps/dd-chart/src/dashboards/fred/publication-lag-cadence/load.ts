import type { Float64, Int32, Utf8 } from "apache-arrow";
import { palette } from "../../../palette";
import { scan } from "../scan";

const ramp = palette.sequential.continuous;

/** FRED's `frequency_short`, how far apart a series' dates are: the more frequent the darker. */
export const FREQUENCIES = [
  { id: "D", label: "Daily", period: "day", days: 1, color: ramp(1.25) },
  { id: "W", label: "Weekly", period: "week", days: 7, color: ramp(1) },
  { id: "M", label: "Monthly", period: "month", days: 365.25 / 12, color: ramp(0.75) },
  { id: "Q", label: "Quarterly", period: "quarter", days: 365.25 / 4, color: ramp(0.5) },
  { id: "A", label: "Annual", period: "year", days: 365.25, color: ramp(0.25) },
] as const;

/** The bands of `series.publication_periodicity`, as words after "published". */
const CADENCES: Readonly<Record<string, string>> = {
  daily: "daily",
  weekly: "weekly",
  biweekly: "every two weeks",
  monthly: "monthly",
  quarterly: "quarterly",
  semiannual: "twice a year",
  annual: "once a year",
  multiyear: "less than once a year",
};

/** The series of one current release, of one frequency, published at one cadence. */
export interface Group {
  readonly release: string;
  readonly frequency: (typeof FREQUENCIES)[number];
  /** In words: "twice a year". */
  readonly cadence: string;
  readonly series: number;
  /** Median over the series of each one's median days from a period's last day to its first figure. */
  readonly lag: number;
  /** Median over the series of each one's median days between its last 13 publications. */
  readonly gap: number;
  /** Publications per period of the stated frequency: the period's length over `gap`. */
  readonly perPeriod: number;
  /** The month any of them was last published, as year × 12 + month − 1. */
  readonly last: number;
  /** The group's most viewed series. */
  readonly exampleId: string;
  readonly exampleTitle: string;
}

/**
 * When each series' figures arrive and how often it is republished, largest group first. A
 * publication brings a new period when its newest date is later than every earlier one's. A series'
 * first vintage is the day ALFRED began tracking it, not a publication, so it gives no lag or gap.
 * Reads the columns of `observations` the vintage map reads, so `scan` finds them in the file cache.
 */
export async function loadGroups(): Promise<Group[]> {
  const rows = await scan<{
    frequency: Utf8;
    release: Utf8;
    cadence: Utf8;
    series: Int32;
    lag: Float64;
    gap: Float64;
    last: Int32;
    exampleId: Utf8;
    exampleTitle: Utf8;
  }>(`with pubs as (
  select series_id, as_at_basis, dd_as_at_date::date as v, max(date) as newest
  from lake.data.fred.series.observations
  where as_at_basis <> 'last_modified'
  group by all
), runs as (
  select *,
    max(newest) over (w rows between unbounded preceding and 1 preceding) as before,
    v - lag(v) over (partition by series_id, as_at_basis order by v) as gap,
    row_number() over (partition by series_id order by v desc) as k
  from pubs
  window w as (partition by series_id order by v)
), per as (
  select s.series_id, s.title, s.popularity, s.last_publication,
    s.frequency_short as frequency, s.publication_periodicity as cadence,
    median(x.v - case s.frequency_short
      when 'M' then last_day(x.newest)
      when 'Q' then last_day(x.newest + interval 2 month)
      when 'A' then last_day(x.newest + interval 11 month)
      else x.newest end) filter (x.newest > x.before) as lag,
    quantile_disc(x.gap, 0.5) filter (x.k <= 12) as gap
  from runs x join lake.data.fred.series.series s using (series_id)
  group by all
)
select frequency, r.release_name as release, cadence, count(*)::int as series,
  median(lag) as lag, median(gap) as gap,
  max(year(last_publication) * 12 + month(last_publication) - 1)::int as last,
  arg_max(series_id, (popularity, series_id)) as "exampleId",
  arg_max(title, (popularity, series_id)) as "exampleTitle"
from per join lake.data.fred.series._releases r using (series_id)
where r.current and lag is not null and gap is not null
group by all
order by series desc, release`);
  if (rows.length === 0) throw new Error("No series in lake.data.fred.series has two publications");
  return rows.flatMap((r) => {
    const frequency = FREQUENCIES.find((f) => f.id === r.frequency);
    const cadence = CADENCES[r.cadence];
    if (frequency === undefined || cadence === undefined) return [];
    return [{ ...r, frequency, cadence, perPeriod: frequency.days / r.gap }];
  });
}
