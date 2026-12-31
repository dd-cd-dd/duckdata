import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { SECTORS, SHORT_SECTORS, TOTAL, isSector } from "../data";
import { formatChange } from "../format";
import { groupBy } from "../stats";

/** One supersector in one state (or "" for the 50 states and DC pooled) in one year. */
export interface Point {
  readonly fips: string;
  readonly name: string;
  readonly year: number;
  /** Its share of all nonfarm jobs there, and the change in that since the first year: fractions. */
  readonly share: number;
  readonly change: number;
  /** Not published, so the total less the other nine. */
  readonly filled: boolean;
}

/** One state's points in one panel, by year. */
export interface Line {
  readonly points: readonly Point[];
  readonly first: Point;
  readonly last: Point;
}

export interface Panel {
  readonly code: string;
  readonly name: string;
  /** The states, DC and the territories, from the highest change to the lowest. */
  readonly states: readonly Line[];
  readonly nation: Line;
}

export interface Shift {
  readonly firstYear: number;
  readonly lastYear: number;
  /** By the nation's change in share, largest gain first. */
  readonly panels: readonly Panel[];
  /** Every state's name by its FIPS code, in the names' order. */
  readonly states: ReadonlyMap<string, string>;
  /** The lowest and highest change, the y domain every panel shares. */
  readonly domain: readonly [number, number];
}

/**
 * The ten supersectors sum to the total to within rounding, so the one that Florida and Puerto Rico
 * lack in early years (mining, logging and construction) is the total less the other nine. A year
 * missing more is left out, as are those before 1990, which have only the total.
 */
export async function loadShift(): Promise<Shift> {
  const rows = await query<{
    code: Utf8;
    fips: Utf8;
    name: Utf8;
    year: Int32;
    share: Float64;
    change: Float64;
    filled: Bool;
  }>(`with jobs as (
  select year::int as year, state_fips as fips, state_name as name, industry_code as code,
    employment_not_seasonally_adjusted as jobs
  from lake.data.bls.sae.state_annual
  where industry_level in ('total', 'supersector')
), totals as (
  select year, fips, name, max(jobs) filter (code = '${TOTAL}') as total,
    total - sum(jobs) filter (code != '${TOTAL}') as rest
  from jobs
  group by all
  having count(*) >= 10
), filled as (
  select code, fips, name, year, coalesce(jobs, rest) as jobs, total, jobs is null as filled
  from totals
  cross join (select distinct code from jobs where code != '${TOTAL}')
  left join jobs using (year, fips, name, code)
), pooled as (
  from filled
  union all
  -- Puerto Rico (72) and the Virgin Islands (78) are left out.
  select code, '', '50 states and DC', year, sum(jobs), sum(total), false
  from filled where fips <= '56' group by code, year
)
select code, fips, name, year, jobs / total as share, filled,
  share - first(share) over (partition by code, fips order by year) as change
from pooled
order by name, year`);
  const panels = [...groupBy(rows, (r) => r.code)].flatMap(([code, own]): Panel[] => {
    const lines = [...groupBy(own, (p) => p.fips).values()].flatMap((points): Line[] => {
      const [first, last] = [points[0], points.at(-1)];
      return first && last ? [{ points, first, last }] : [];
    });
    const nation = lines.find((l) => l.first.fips === "");
    if (nation === undefined || !isSector(code)) return [];
    const states = lines
      .filter((l) => l !== nation)
      .toSorted((a, b) => b.last.change - a.last.change);
    return [{ code, name: SHORT_SECTORS[code] ?? SECTORS[code], states, nation }];
  });
  const years = rows.map((r) => r.year);
  const changes = rows.map((r) => r.change);
  return {
    firstYear: Math.min(...years),
    lastYear: Math.max(...years),
    panels: panels.toSorted((a, b) => b.nation.last.change - a.nation.last.change),
    states: new Map(rows.filter((r) => r.fips !== "").map((r) => [r.fips, r.name])),
    domain: [Math.min(...changes), Math.max(...changes)],
  };
}

/** "+6.8 pts", "−17.3 pts": a change in share, in percentage points. */
export const formatPoints = (change: number): string => formatChange(change).replace("%", " pts");
