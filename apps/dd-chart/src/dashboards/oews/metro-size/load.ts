import type { Bool, Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { loadYear } from "../data";

/**
 * Three even steps of the palette's sequential scale around its clearest colour: darker is higher
 * pay. They start where it shows on the background, and stop short of the tail's end, which looks like ink.
 */
export const LEVELS = [
  { id: "p90", label: "90th percentile", color: palette.sequential.continuous(1.3) },
  { id: "median", label: "Median", color: palette.sequential.continuous(1) },
  { id: "p10", label: "10th percentile", color: palette.sequential.continuous(0.7) },
] as const;
export type Level = (typeof LEVELS)[number];

/** One local labour market's all-occupations row: a metro where neither flag is set. */
export interface Area {
  readonly code: string;
  readonly name: string;
  /** An OEWS grouping of a state's rural counties, so its size is an artefact. */
  readonly nonmetro: boolean;
  /** Puerto Rico's metros and non-metro area, Guam or the Virgin Islands: far below the rest on pay. */
  readonly territory: boolean;
  /** Wage-and-salary jobs in all occupations. */
  readonly jobs: number;
  /** Annual pay, nominal USD. */
  readonly p10: number;
  readonly median: number;
  readonly p90: number;
}

export interface Size {
  /** Largest first. */
  readonly areas: readonly Area[];
  /** Per level, the least-squares line of log pay on log jobs over the metros. */
  readonly fits: readonly (Level & {
    readonly slope: number;
    readonly pay: (jobs: number) => number;
  })[];
  /** The metros' fewest and most jobs, which the lines are drawn between. */
  readonly span: readonly [number, number];
}

/** The all-occupations row of every metro and non-metro area in the latest May. */
export async function loadSize(): Promise<Size> {
  const year = await loadYear();
  const cols = `employment::double as jobs, annual_p10_wage as p10, annual_median_wage as median,
  annual_p90_wage as p90`;
  const where = `year = ${String(year)} and occupation_code = '00-0000'
  and employment is not null and annual_p90_wage is not null`;
  const areas = await fetched<{
    code: Utf8;
    name: Utf8;
    nonmetro: Bool;
    territory: Bool;
    jobs: Float64;
    p10: Float64;
    median: Float64;
    p90: Float64;
  }>(
    `select metro_code as code, metro_name as name, false as nonmetro,
  metro_name like '%, PR' as territory, ${cols}
from lake.data.bls.oews.metro where ${where}
union all
select nonmetro_code, nonmetro_name, state_fips < '60', state_fips >= '60', ${cols}
from lake.data.bls.oews.nonmetro where ${where}
order by jobs desc`,
    { by: "year", values: [year] },
  );
  const metros = areas.filter((a) => !a.nonmetro && !a.territory);
  if (metros.length < 2) throw new Error(`Too few metros for May ${String(year)}`);
  const jobs = metros.map((a) => a.jobs);
  const mean = (of: (a: Area) => number) => metros.reduce((s, a) => s + of(a), 0) / metros.length;
  const mx = mean((a) => Math.log(a.jobs));
  const variance = mean((a) => (Math.log(a.jobs) - mx) ** 2);
  return {
    areas,
    fits: LEVELS.map((l) => {
      const my = mean((a) => Math.log(a[l.id]));
      const slope = mean((a) => (Math.log(a.jobs) - mx) * Math.log(a[l.id])) / variance;
      return { ...l, slope, pay: (n) => Math.exp(my + slope * (Math.log(n) - mx)) };
    }),
    span: [Math.min(...jobs), Math.max(...jobs)],
  };
}
