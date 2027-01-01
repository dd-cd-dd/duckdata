import type { Float64, Int16, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink } from "../../../palette";
import { LESS, MORE } from "../data";

/** The two hourly wages of all jobs the chart follows, a panel each, and their names. */
export const MEASURES = [
  ["p10", "10th percentile"],
  ["median", "Median"],
] as const;
export type Measure = (typeof MEASURES)[number][0];

/** How many states at each end of the last May's floors are drawn in colour and named. */
export const EDGE = 3;

/** One May estimate for one place. Wages are nominal USD an hour. */
export interface Point {
  readonly year: number;
  readonly p10: number;
  readonly median: number;
}

export interface Place {
  readonly name: string;
  /** Its line's: LESS and MORE for the lowest and highest floors, grey for the states between. */
  readonly color: string;
  /** In year order, one per published May. */
  readonly points: readonly Point[];
}

/** The state and May under the pointer or the keyboard, and the panel it was picked in. */
export interface Pointed {
  readonly place: Place;
  readonly point: Point;
  readonly measure: Measure;
}

export interface Floor {
  /** The first and last May. */
  readonly from: number;
  readonly to: number;
  /** The 50 states, lowest 10th percentile in the last May first. */
  readonly states: readonly Place[];
  /** The nation's own all-occupations row, not a sum of the states. */
  readonly nation: Place;
}

/**
 * Every state's all-occupations wages in every May, beside the nation's. Left out are the
 * territories (state_fips 60 and up), far below every state, and the District of Columbia, a city
 * whose median is near 1.8 times the nation's: either would stretch the shared scale.
 */
export async function loadFloor(): Promise<Floor> {
  const rows = await fetched<{ year: Int16; name: Utf8; p10: Float64; median: Float64 }>(
    `select year, state_name as name, hourly_p10_wage as p10, hourly_median_wage as median
from lake.data.bls.oews.state
where occupation_code = '00-0000' and state_fips < '60' and state_fips <> '11'
  and hourly_p10_wage is not null and hourly_median_wage is not null
union all
select year, 'US', hourly_p10_wage, hourly_median_wage
from lake.data.bls.oews.national_occupation
where occupation_code = '00-0000'
  and hourly_p10_wage is not null and hourly_median_wage is not null
order by year`,
  );
  const pointsOf = (name: string): Point[] => rows.filter((r) => r.name === name);
  const nation = { name: "US", color: ink.primary, points: pointsOf("US") };
  const [first, last] = [nation.points[0], nation.points.at(-1)];
  if (first === undefined || last === undefined)
    throw new Error("No all-occupations wages for the nation");
  const states = [...new Set(rows.map((r) => r.name))]
    .filter((name) => name !== nation.name)
    .map((name) => ({ name, points: pointsOf(name) }))
    .toSorted((a, b) => (a.points.at(-1)?.p10 ?? 0) - (b.points.at(-1)?.p10 ?? 0))
    .map((s, i, all): Place => {
      const color = i < EDGE ? LESS : i >= all.length - EDGE ? MORE : ink.axis;
      return { ...s, color };
    });
  return { from: first.year, to: last.year, states, nation };
}

/** The point for `year`, if that May was published for the place. */
export const at = (place: Place, year: number): Point | undefined =>
  place.points.find((p) => p.year === year);

/** An hourly wage: "$8.11". */
export const formatHourly = (n: number): string => `$${n.toFixed(2)}`;
