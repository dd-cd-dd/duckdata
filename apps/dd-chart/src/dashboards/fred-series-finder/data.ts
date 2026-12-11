import type { Float64, Int64, Utf8 } from "apache-arrow";
import { query } from "../../access";

export const FREQUENCIES = ["D", "W", "BW", "M", "Q", "SA", "A", "5Y", "10Y", "Other"] as const;
export const ADJUSTMENTS = ["NSA", "SA", "SAAR", "SSA", "NSAAR"] as const;
export const RECENCIES = ["1 week", "1 month", "3 months", "1 year", "5 years", "older"] as const;
export const DECADES = [
  "pre-1900",
  "1900s",
  "1910s",
  "1920s",
  "1930s",
  "1940s",
  "1950s",
  "1960s",
  "1970s",
  "1980s",
  "1990s",
  "2000s",
  "2010s",
  "2020s",
] as const;

export interface Filters {
  search: string;
  frequencies: string[];
  adjustments: string[];
  recencies: string[];
  units: string;
  release: string;
  source: string;
  minPopularity: number;
  minSpanYears: number;
}

export const EMPTY_FILTERS: Filters = {
  search: "",
  frequencies: [],
  adjustments: [],
  recencies: [],
  units: "",
  release: "",
  source: "",
  minPopularity: 0,
  minSpanYears: 0,
};

export interface Option {
  value: string;
  n: number;
}
export interface Options {
  frequencies: Option[];
  adjustments: Option[];
  units: Option[];
  releases: Option[];
  sources: Option[];
}
export interface HeatCell {
  x: string;
  y: string;
  n: number;
}
export interface Heat {
  cells: HeatCell[];
  x: string[];
  y: string[];
}
export interface TopSeries {
  id: string;
  title: string;
  popularity: number;
}
export interface ScatterPoint {
  id: string;
  title: string;
  frequency: string;
  popularity: number;
  spanYears: number;
  updatedDays: number;
}
export interface ResultRow {
  id: string;
  title: string;
  frequency: string;
  units: string;
  adjustment: string;
  observationStart: string;
  observationEnd: string;
  lastUpdated: string;
  popularity: number;
  release: string;
  source: string;
}
export interface Snapshot {
  count: number;
  top: TopSeries[];
  unitsByFrequency: Heat;
  recencyByFrequency: Heat;
  recencyByDecade: Heat;
  scatter: ScatterPoint[];
  results: ResultRow[];
}

let loaded: Promise<unknown> | undefined;
const load = () =>
  (loaded ??= query<{ Count: Int64 }>(`
    create or replace temp table fred_finder as
    with release_source as (
      select sr.id as release_id, arg_min(s.name, s.id) as source
      from lake.raw.fred.catalog.source_releases sr
      join lake.raw.fred.catalog.sources s on s.id = sr.source_id
      group by sr.id
    )
    select r.id, r.title,
      case r.frequency_short when '10 Year' then '10Y' when 'NA' then 'Other' else r.frequency_short end as frequency,
      r.units, r.seasonal_adjustment_short as adjustment,
      r.observation_start::date as observation_start, r.observation_end::date as observation_end,
      r.last_updated::timestamptz as last_updated, r.popularity::integer as popularity,
      rel.name as release, rs.source,
      date_diff('day', r.observation_start::date, r.observation_end::date) / 365.25 as span_years,
      date_diff('day', r.last_updated::timestamptz, now()) as updated_days,
      case when updated_days <= 7 then '1 week' when updated_days <= 31 then '1 month' when updated_days <= 92 then '3 months'
           when updated_days <= 366 then '1 year' when updated_days <= 1827 then '5 years' else 'older' end as recency,
      case when year(r.observation_start::date) < 1900 then 'pre-1900'
           else (year(r.observation_start::date) // 10 * 10)::varchar || 's' end as start_decade
    from lake.raw.fred.catalog.release_series r
    join lake.raw.fred.catalog.releases rel on rel.id = r.release_id
    join release_source rs on rs.release_id = r.release_id
  `));

const lit = (s: string) => `'${s.replaceAll("'", "''")}'`;

export async function options(): Promise<Options> {
  await load();
  const by = (column: string, limit = 1_000_000) =>
    query<{ value: Utf8; n: Float64 }>(
      `select ${column} as value, count(*)::double as n from fred_finder group by all order by n desc, value limit ${String(limit)}`,
    );
  const [frequencies, adjustments, units, releases, sources] = await Promise.all([
    by("frequency"),
    by("adjustment"),
    by("units", 200),
    by("release"),
    by("source"),
  ]);
  return { frequencies, adjustments, units, releases, sources };
}

let queue: Promise<unknown> = Promise.resolve();

export function snapshot(f: Filters): Promise<Snapshot> {
  const run = queue.then(async (): Promise<Snapshot> => {
    await load();
    const where = [
      ...f.search
        .split(/\s+/)
        .filter((w) => w !== "")
        .map((w) => `contains(lower(id || ' ' || title), lower(${lit(w)}))`),
      ...(
        [
          ["frequency", f.frequencies],
          ["adjustment", f.adjustments],
          ["recency", f.recencies],
        ] as const
      )
        .filter(([, values]) => values.length > 0)
        .map(([column, values]) => `${column} in (${values.map(lit).join(", ")})`),
      ...(
        [
          ["units", f.units],
          ["release", f.release],
          ["source", f.source],
        ] as const
      )
        .filter(([, value]) => value !== "")
        .map(([column, value]) => `${column} = ${lit(value)}`),
      ...(f.minPopularity > 0 ? [`popularity >= ${String(f.minPopularity)}`] : []),
      ...(f.minSpanYears > 0 ? [`span_years >= ${String(f.minSpanYears)}`] : []),
    ].join(" and ");
    await query<{ Count: Int64 }>(
      `create or replace temp table fred_match as select * from fred_finder where ${where === "" ? "true" : where}`,
    );

    // Keeps only the categories that occur, in the given order.
    const heat = (
      cells: HeatCell[],
      xOrder: readonly string[],
      yOrder: readonly string[],
    ): Heat => ({
      cells,
      x: xOrder.filter((x) => cells.some((c) => c.x === x)),
      y: yOrder.filter((y) => cells.some((c) => c.y === y)),
    });
    const cellQuery = (x: string, y: string) =>
      query<{ x: Utf8; y: Utf8; n: Float64 }>(
        `select ${x} as x, ${y} as y, count(*)::double as n from fred_match group by all`,
      );

    const [count, top, unitCells, recencyFrequency, recencyDecade, scatter, results] =
      await Promise.all([
        query<{ n: Float64 }>("select count(*)::double as n from fred_match"),
        query<{ id: Utf8; title: Utf8; popularity: Float64 }>(
          "select id, title, popularity::double as popularity from fred_match order by popularity desc, id limit 20",
        ),
        query<{ x: Utf8; y: Utf8; n: Float64 }>(`
        with top as (select units from fred_match group by units order by count(*) desc, units limit 12)
        select m.frequency as x, coalesce(top.units, 'Other') as y, count(*)::double as n
        from fred_match m left join top on top.units = m.units group by all
      `),
        cellQuery("frequency", "recency"),
        cellQuery("start_decade", "recency"),
        query<{
          id: Utf8;
          title: Utf8;
          frequency: Utf8;
          popularity: Float64;
          spanYears: Float64;
          updatedDays: Float64;
        }>(
          `select id, title, frequency, popularity::double as popularity, span_years as "spanYears", updated_days::double as "updatedDays" from fred_match order by popularity desc, id limit 2000`,
        ),
        query<{
          id: Utf8;
          title: Utf8;
          frequency: Utf8;
          units: Utf8;
          adjustment: Utf8;
          observationStart: Utf8;
          observationEnd: Utf8;
          lastUpdated: Utf8;
          popularity: Float64;
          release: Utf8;
          source: Utf8;
        }>(
          `select id, title, frequency, units, adjustment, strftime(observation_start, '%Y-%m-%d') as "observationStart", strftime(observation_end, '%Y-%m-%d') as "observationEnd", strftime(last_updated, '%Y-%m-%d') as "lastUpdated", popularity::double as popularity, release, source from fred_match order by popularity desc, id limit 200`,
        ),
      ]);

    const totals = new Map<string, number>();
    for (const c of unitCells) totals.set(c.y, (totals.get(c.y) ?? 0) + c.n);
    const unitOrder = [...totals.keys()]
      .filter((u) => u !== "Other")
      .sort((a, b) => (totals.get(b) ?? 0) - (totals.get(a) ?? 0) || a.localeCompare(b));

    return {
      count: count[0]?.n ?? 0,
      top,
      unitsByFrequency: heat(unitCells, FREQUENCIES, [...unitOrder, "Other"]),
      recencyByFrequency: heat(recencyFrequency, FREQUENCIES, RECENCIES),
      recencyByDecade: heat(recencyDecade, DECADES, RECENCIES),
      scatter,
      results,
    };
  });
  queue = run.catch(() => undefined);
  return run;
}
