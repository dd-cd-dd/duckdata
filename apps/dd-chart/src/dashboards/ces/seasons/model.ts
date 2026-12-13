import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { NONFARM } from "../data";
import { formatYears } from "../format";

/** The windows a reader can pick: whole decades, then the full years since 2020-2021's distortion. */
export type Era = "1950s" | "1960s" | "1970s" | "1980s" | "1990s" | "2000s" | "2010s" | "recent";
export const ERAS: readonly {
  readonly value: Era;
  readonly label: string;
  readonly from: number;
}[] = [
  { value: "1950s", label: "1950s", from: 1950 },
  { value: "1960s", label: "1960s", from: 1960 },
  { value: "1970s", label: "1970s", from: 1970 },
  { value: "1980s", label: "1980s", from: 1980 },
  { value: "1990s", label: "1990s", from: 1990 },
  { value: "2000s", label: "2000s", from: 2000 },
  { value: "2010s", label: "2010s", from: 2010 },
  // 2020 and 2021 are left out: the pandemic moved the two series apart for reasons not seasonal.
  { value: "recent", label: "Since 2022", from: 2022 },
];

/** One industry's average calendar month over the window; index 0 is January. */
export interface Month {
  /** Unadjusted over adjusted employment, minus 1: what seasonal adjustment takes out, as a share. */
  readonly gap: number;
  /** The same in jobs: unadjusted minus adjusted. */
  readonly jobs: number;
  /** Average change from the month before, unadjusted and adjusted, in jobs. */
  readonly rawChange: number;
  readonly adjustedChange: number;
}

export interface Sector {
  readonly code: string;
  readonly name: string;
  /** A supersector less its sectors shown beside it: `name` is the supersector's. */
  readonly rest: boolean;
  readonly months: readonly Month[];
  /** The months (0-11) of the highest and lowest gap; the swing is between them, as a share and in jobs. */
  readonly high: number;
  readonly low: number;
  readonly swing: number;
  readonly swingJobs: number;
  /** Peak month of the yearly sine fitted to the gaps, 0 (January) to 12, used only for order. */
  readonly peak: number;
}

export interface Seasons {
  readonly first: number;
  readonly last: number;
  readonly total: Sector;
  /** A partition of nonfarm jobs, ordered by when the year peaks; the swingers first. */
  readonly bigger: readonly Sector[];
  readonly smaller: readonly Sector[];
  /** The median size of the adjusted total's month-to-month change over the window, in jobs. */
  readonly typicalChange: number;
}

/**
 * One row per (industry, calendar month) over the era's full years: total nonfarm and a partition
 * of it. Every level-3 sector published in every month of the window is a row; each supersector
 * keeps a row for what its shown sectors leave out (all of it when none is shown), dropped when
 * they add up to it within 0.1%. So before BLS published all of a supersector's sectors (state and
 * local government from 1955, transportation 1972, most others 1990) its remainder stands in. Both
 * adjustments add up the same way. The window starts a month early, so January has a change from
 * the December before.
 */
function sql(from: number, to: number | undefined): string {
  const end = to === undefined ? "" : ` and date < DATE '${String(to + 1)}-01-01'`;
  return `with w as (
  select industry_code, date,
    any_value(industry_name) as name, any_value(display_level) as level,
    any_value(supersector_industry_code) as parent,
    sum(employment) filter (where not seasonally_adjusted)::double as nsa,
    sum(employment) filter (where seasonally_adjusted)::double as sa
  from lake.data.bls.ces.monthly
  where date >= DATE '${String(from - 1)}-12-01'${end} and display_level in (0, 2, 3)
  group by industry_code, date
), full_years as (
  select year(date) as year from w
  where industry_code = '${NONFARM}' and year(date) >= ${String(from)} and nsa is not null and sa is not null
  group by 1 having count(*) = 12
), whole as (
  select industry_code from w semi join full_years on year(w.date) = full_years.year
  where nsa is not null and sa is not null
  group by 1 having count(*) = 12 * (select count(*) from full_years)
), kids as (
  select parent, date, sum(nsa) as nsa, sum(sa) as sa from w
  where level = 3 and industry_code in (select industry_code from whole) group by all
), series as (
  select industry_code as code, name, false as rest, date, nsa, sa, nsa as outer_nsa from w
  where level = 0 or (level = 3 and industry_code in (select industry_code from whole))
  union all
  select p.industry_code, p.name, k.parent is not null, p.date,
    p.nsa - coalesce(k.nsa, 0), p.sa - coalesce(k.sa, 0), p.nsa
  from w p left join kids k on k.parent = p.industry_code and k.date = p.date
  where p.level = 2 and p.industry_code in (select industry_code from whole)
), d as (
  select *, nsa - lag(nsa) over p as nsa_change, sa - lag(sa) over p as sa_change
  from series window p as (partition by code order by date)
), inside as (select d.* from d semi join full_years on year(d.date) = full_years.year)
select code, any_value(name) as name, bool_or(rest) as rest, month(date)::int as month,
  avg(nsa / sa - 1) as gap, avg(nsa - sa) as jobs,
  coalesce(avg(nsa_change), 0) as raw_change, coalesce(avg(sa_change), 0) as adjusted_change,
  (select min(year) from full_years)::int as first, (select max(year) from full_years)::int as last,
  (select median(abs(sa_change)) from inside where code = '${NONFARM}')::double as typical
from inside
group by code, month
having count(*) = (select count(*) from full_years) and min(abs(nsa) / outer_nsa) > 0.001
order by code, month`;
}

const loads = new Map<Era, Promise<Seasons>>();

/** The era's seasons, read once per era and kept. */
export function loadSeasons(era: Era): Promise<Seasons> {
  const known = loads.get(era);
  if (known !== undefined) return known;
  const index = ERAS.findIndex((e) => e.value === era);
  const from = ERAS[index]?.from ?? 2022;
  const next = ERAS[index + 1];
  const load = build(from, next === undefined ? undefined : Math.min(from + 9, next.from - 1));
  loads.set(era, load);
  // A failure is not kept, so picking the era again retries.
  load.catch(() => loads.delete(era));
  return load;
}

async function build(from: number, to: number | undefined): Promise<Seasons> {
  const rows = await query<{
    code: Utf8;
    name: Utf8;
    rest: Bool;
    month: Int32;
    gap: Float64;
    jobs: Float64;
    raw_change: Float64;
    adjusted_change: Float64;
    first: Int32;
    last: Int32;
    typical: Float64;
  }>(sql(from, to));
  const head = rows[0];
  if (head === undefined) throw new Error("lake.data.bls.ces.monthly returned no full years");

  const byCode = new Map<string, (typeof rows)[number][]>();
  for (const row of rows) byCode.set(row.code, [...(byCode.get(row.code) ?? []), row]);
  const sectors: Sector[] = [];
  for (const [code, list] of byCode) {
    // Only industries with every calendar month; the query already demands every year of each.
    if (list.length !== 12) continue;
    const months = list
      .toSorted((a, b) => a.month - b.month)
      .map((r) => ({
        gap: r.gap,
        jobs: r.jobs,
        rawChange: r.raw_change,
        adjustedChange: r.adjusted_change,
      }));
    const gaps = months.map((m) => m.gap);
    const high = gaps.indexOf(Math.max(...gaps));
    const low = gaps.indexOf(Math.min(...gaps));
    const [cos, sin] = months.reduce(
      ([c, s], m, i) => [
        c + m.gap * Math.cos((i * Math.PI) / 6),
        s + m.gap * Math.sin((i * Math.PI) / 6),
      ],
      [0, 0],
    );
    sectors.push({
      code,
      name: list[0]?.name ?? code,
      rest: list[0]?.rest ?? false,
      months,
      high,
      low,
      swing: (months[high]?.gap ?? 0) - (months[low]?.gap ?? 0),
      swingJobs: (months[high]?.jobs ?? 0) - (months[low]?.jobs ?? 0),
      peak: ((((Math.atan2(sin, cos) * 6) / Math.PI) % 12) + 12) % 12,
    });
  }
  const total = sectors.find((s) => s.code === NONFARM);
  if (total === undefined) throw new Error("total nonfarm is missing from the window");
  // Cyclic order by peak month from March: summer peaks, then December's, then the school year's.
  const phase = (s: Sector) => (s.peak - 2 + 12) % 12;
  const rest = sectors.filter((s) => s !== total);
  return {
    first: head.first,
    last: head.last,
    total,
    bigger: rest.filter((s) => s.swing > total.swing).toSorted((a, b) => phase(a) - phase(b)),
    smaller: rest.filter((s) => s.swing <= total.swing).toSorted((a, b) => b.swing - a.swing),
    typicalChange: head.typical,
  };
}

/** The window in words: "2022–25". */
export const formatWindow = (s: Seasons): string => formatYears(s.first, s.last);

/** A row's label: "Rest of government" for what a supersector's shown sectors leave out. */
export const label = (s: Sector): string =>
  s.rest ? `Rest of ${s.name.slice(0, 1).toLowerCase()}${s.name.slice(1)}` : s.name;
