import type { Float64, Int16, Utf8 } from "apache-arrow";
import { query } from "../../../access";

/** The two hourly wages the chart follows: the 10th percentile and the median of all jobs. */
export type Measure = "p10" | "median";

/** The state under the pointer, the May under it, and the panel it was found in. */
export interface Pointed {
  readonly fips: string;
  readonly year: number;
  readonly measure: Measure;
}

/** One May estimate for one place. Wages are nominal USD an hour. */
export interface Point {
  readonly year: number;
  readonly p10: number;
  readonly median: number;
}

/** A state (or DC, or the nation): its points in year order, one per published May. */
export interface Place {
  readonly fips: string;
  readonly name: string;
  readonly points: readonly Point[];
}

export interface Floor {
  /** The first and last May. */
  readonly from: number;
  readonly to: number;
  /** The 50 states, by name. */
  readonly states: readonly Place[];
  /** The nation's own all-occupations row, not a sum of the states. */
  readonly nation: Place;
  /**
   * The District of Columbia, kept off the chart: a city whose median is near 1.8 times the
   * nation's would stretch the shared scale for one line, and it is not a state.
   */
  readonly dc: Place;
  /** Where each state stands at the last May on the 10th percentile: lowest first. */
  readonly ranked: readonly Place[];
}

/**
 * Every state's and DC's all-occupations row in every May, beside the nation's: 15 yearly files of
 * the state table and of national_occupation, five columns of each. Territories (state_fips 60 and
 * up) are left out: they sit far below every state and do not add up to the nation.
 */
export async function loadFloor(): Promise<Floor> {
  const rows = await query<{
    year: Int16;
    fips: Utf8;
    name: Utf8;
    p10: Float64;
    median: Float64;
  }>(
    `select year, state_fips as fips, state_name as name, hourly_p10_wage as p10,
  hourly_median_wage as median
from lake.data.bls.oews.state
where occupation_code = '00-0000' and state_fips < '60'
  and hourly_p10_wage is not null and hourly_median_wage is not null
union all
select year, '00', 'United States', hourly_p10_wage, hourly_median_wage
from lake.data.bls.oews.national_occupation
where occupation_code = '00-0000'
  and hourly_p10_wage is not null and hourly_median_wage is not null
order by fips, year`,
  );
  // A May with either wage unpublished is left out of that place's line (in SQL), not drawn as zero.
  const places = new Map<string, { name: string; points: Point[] }>();
  for (const r of rows) {
    const place = places.get(r.fips) ?? { name: r.name, points: [] };
    place.points.push({ year: r.year, p10: r.p10, median: r.median });
    places.set(r.fips, place);
  }
  const all = [...places].map(([fips, p]): Place => ({ fips, ...p }));
  const [nation, dc] = [all.find((p) => p.fips === "00"), all.find((p) => p.fips === "11")];
  const states = all
    .filter((p) => p.fips !== "00" && p.fips !== "11")
    .toSorted((a, b) => a.name.localeCompare(b.name));
  const years = (nation?.points ?? []).map((p) => p.year);
  const [from, to] = [Math.min(...years), Math.max(...years)];
  if (nation === undefined || dc === undefined || states.length === 0 || years.length < 2)
    throw new Error("No all-occupations wages for the states and the nation");
  const last = (p: Place): number => p.points.find((q) => q.year === to)?.p10 ?? NaN;
  const ranked = states.filter((p) => !Number.isNaN(last(p))).toSorted((a, b) => last(a) - last(b));
  return { from, to, states, nation, dc, ranked };
}

/** The point for `year`, if that May was published for the place. */
export const at = (place: Place, year: number): Point | undefined =>
  place.points.find((p) => p.year === year);

/** An hourly wage: "$8.11". */
export const formatHourly = (n: number): string => `$${n.toFixed(2)}`;
/** "$8", "$12.50" for an axis tick. */
export const formatTick = (n: number): string =>
  Number.isInteger(n) ? `$${String(n)}` : `$${n.toFixed(2)}`;
