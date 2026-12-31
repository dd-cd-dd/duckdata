import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { NONFARM } from "../data";
import { formatYears } from "../format";

/** The first full years since the pandemic, which moved the two series apart for reasons not seasonal. */
export const RECENT = 2022;
/** The windows a reader can pick, by first year: whole decades, then every full year from RECENT. */
export const ERAS = [1950, 1960, 1970, 1980, 1990, 2000, 2010, RECENT].map((from) => ({
  value: from,
  label: from === RECENT ? `Since ${String(from)}` : `${String(from)}s`,
}));

/**
 * One row per (industry, calendar month), averaged over the window's full years: total nonfarm and a
 * partition of it. Every level-3 sector published in every month of the window is a row; each
 * supersector keeps a row for what its shown sectors leave out (all of it when none is shown),
 * dropped when they add up to it within 0.1%. So before BLS published all of a supersector's sectors
 * (state and local government from 1955, transportation 1972, most others 1990) its remainder stands
 * in. The window starts a month early, so January has a change from the December before.
 */
const readMonths = (from: number) => {
  const end = from === RECENT ? "" : ` and date < DATE '${String(from + 10)}-01-01'`;
  return query<{
    code: Utf8;
    name: Utf8;
    /** A supersector less its sectors shown beside it: `name` is the supersector's. */
    rest: Bool;
    /** 0 is January. */
    month: Int32;
    /** Unadjusted over adjusted employment, minus 1: what seasonal adjustment takes out, as a share. */
    gap: Float64;
    /** The same in jobs: unadjusted minus adjusted. */
    jobs: Float64;
    /** Average change from the month before, unadjusted and adjusted, in jobs. */
    rawChange: Float64;
    adjustedChange: Float64;
    /** The window's last full year. */
    last: Int32;
  }>(`with w as (
  select industry_code as code, date,
    any_value(industry_name) as name, any_value(display_level) as level,
    any_value(supersector_industry_code) as parent,
    sum(employment) filter (where not seasonally_adjusted) as nsa,
    sum(employment) filter (where seasonally_adjusted) as sa
  from lake.data.bls.ces.monthly
  where date >= DATE '${String(from - 1)}-12-01'${end} and display_level in (0, 2, 3)
  group by industry_code, date
  qualify year(date) < year(max(date) over () + interval 1 month)
), whole as (
  select code from w where year(date) >= ${String(from)}
  group by code having count(*) = (select count(distinct date) from w where year(date) >= ${String(from)})
), kids as (
  select parent, date, sum(nsa) as nsa, sum(sa) as sa
  from w semi join whole using (code) where level = 3 group by all
), series as (
  select code, name, false as rest, date, nsa, sa, nsa as outer_nsa
  from w semi join whole using (code) where level in (0, 3)
  union all
  select w.code, name, k.parent is not null, w.date,
    w.nsa - coalesce(k.nsa, 0), w.sa - coalesce(k.sa, 0), w.nsa
  from w left join kids k on k.parent = w.code and k.date = w.date
  where level = 2
), d as (
  select *, nsa - lag(nsa) over p as nsa_change, sa - lag(sa) over p as sa_change
  from series window p as (partition by code order by date)
)
select code, any_value(name) as name, bool_or(rest) as rest, (month(date) - 1)::int as month,
  avg(nsa / sa - 1) as gap, avg(nsa - sa) as jobs,
  avg(nsa_change) as rawChange, avg(sa_change) as adjustedChange,
  (select max(year(date)) from w)::int as last
from d where year(date) >= ${String(from)}
group by code, month
having min(abs(nsa) / outer_nsa) > 0.001
order by code, month`);
};

async function readSeasons(from: number) {
  const rows = await readMonths(from);
  const sectors = [...new Set(rows.map((r) => r.code))].flatMap((code) => {
    const months = rows.filter((r) => r.code === code);
    const [first] = months;
    // A remainder near the 0.1% cut can lose single months; it is left out whole.
    if (first === undefined || months.length !== 12) return [];
    const { name, rest } = first;
    const high = months.reduce((a, b) => (b.gap > a.gap ? b : a));
    const low = months.reduce((a, b) => (b.gap < a.gap ? b : a));
    const wave = (of: (angle: number) => number) =>
      months.reduce((sum, m) => sum + m.gap * of((m.month * Math.PI) / 6), 0);
    return [
      {
        code,
        label: rest ? `Rest of ${name.slice(0, 1).toLowerCase()}${name.slice(1)}` : name,
        note: rest ? `${name} less its sectors shown here.` : undefined,
        months,
        /** The months of the highest and lowest gap; the swing is between them, as a share and in jobs. */
        high,
        low,
        swing: high.gap - low.gap,
        swingJobs: high.jobs - low.jobs,
        /** When the yearly sine fitted to the gaps peaks, in months from March: summer, then December, then the school year. */
        peak: ((Math.atan2(wave(Math.sin), wave(Math.cos)) * 6) / Math.PI + 22) % 12,
      },
    ];
  });
  const total = sectors.find((s) => s.code === NONFARM);
  if (total === undefined) throw new Error("total nonfarm is missing from the window");
  const others = sectors.filter((s) => s !== total);
  return {
    /** The full years averaged: "2022–25". */
    years: formatYears(from, total.high.last),
    total,
    // A partition of nonfarm jobs: those that swing by a bigger share than the total, then the rest.
    bigger: others.filter((s) => s.swing > total.swing).toSorted((a, b) => a.peak - b.peak),
    smaller: others.filter((s) => s.swing <= total.swing).toSorted((a, b) => b.swing - a.swing),
  };
}
export type Seasons = Awaited<ReturnType<typeof readSeasons>>;

const loads = new Map<number, Promise<Seasons>>();
/** The seasons of the window from `from`, read once and kept. */
export function loadSeasons(from: number): Promise<Seasons> {
  let load = loads.get(from);
  if (load === undefined) {
    load = readSeasons(from);
    loads.set(from, load);
    // A failure is not kept, so picking the window again retries.
    load.catch(() => loads.delete(from));
  }
  return load;
}
