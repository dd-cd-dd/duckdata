import type { Float64, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { palette } from "../../../palette";
import { YEAR } from "../data";

export type Level = "p10" | "median" | "p90";
/**
 * Three even steps of the palette's sequential scale around its clearest colour: darker is higher
 * pay. They start where it shows on the background, and stop short of the tail's end, which looks like ink.
 */
export const LEVELS: readonly {
  readonly id: Level;
  readonly label: string;
  readonly color: string;
}[] = [
  { id: "p90", label: "90th percentile", color: palette.sequential.continuous(1.3) },
  { id: "median", label: "Median", color: palette.sequential.continuous(1) },
  { id: "p10", label: "10th percentile", color: palette.sequential.continuous(0.7) },
];

/**
 * One local labour market's all-occupations row. `kind` says how it is drawn: a metro in the fit,
 * a non-metro area (an OEWS grouping of rural counties, so its size is an artefact), or a
 * territory (Puerto Rico's metros and non-metro area, Guam, the Virgin Islands), which sits far
 * below everything on pay and is left out of the fit.
 */
export interface Area {
  readonly code: string;
  readonly name: string;
  readonly kind: "metro" | "nonmetro" | "territory";
  /** Wage-and-salary jobs in all occupations. */
  readonly jobs: number;
  /** Annual pay, nominal USD. */
  readonly p10: number;
  readonly median: number;
  readonly p90: number;
}

/** A least-squares line of ln pay on ln jobs over the metros: pay = exp(a) x jobs^slope. */
export interface Fit {
  readonly level: Level;
  readonly slope: number;
  readonly intercept: number;
}

export interface Size {
  /** Largest first. */
  readonly areas: readonly Area[];
  readonly fits: readonly Fit[];
  /** The metro range the fits are drawn over. */
  readonly span: readonly [number, number];
}

function fit(level: Level, metros: readonly Area[]): Fit {
  const xs = metros.map((a) => Math.log(a.jobs));
  const ys = metros.map((a) => Math.log(a[level]));
  const mean = (v: readonly number[]) => v.reduce((s, n) => s + n, 0) / v.length;
  const [mx, my] = [mean(xs), mean(ys)];
  const sum = (f: (x: number, y: number) => number) =>
    xs.reduce((s, x, i) => s + f(x - mx, (ys[i] ?? my) - my), 0);
  const slope = sum((x, y) => x * y) / sum((x) => x * x);
  return { level, slope, intercept: my - slope * mx };
}

/**
 * The all-occupations row of every metro and non-metro area in May YEAR (2024-vintage areas): six columns of two
 * single-year files (about 3 MB over HTTP), 530 rows. The fits run over the metros outside the
 * territories.
 */
export async function loadSize(): Promise<Size> {
  const cols = `employment::double as jobs, annual_p10_wage as p10, annual_median_wage as median,
  annual_p90_wage as p90`;
  const where = `year = ${String(YEAR)} and occupation_code = '00-0000' and employment is not null
  and annual_p10_wage is not null and annual_median_wage is not null and annual_p90_wage is not null`;
  const rows = await query<{
    code: Utf8;
    name: Utf8;
    kind: Utf8;
    jobs: Float64;
    p10: Float64;
    median: Float64;
    p90: Float64;
  }>(`select metro_code as code, metro_name as name,
  if(metro_name like '%, PR', 'territory', 'metro') as kind, ${cols}
from lake.data.bls.oews.metro where ${where}
union all
select nonmetro_code, nonmetro_name, if(state_fips >= '60', 'territory', 'nonmetro'), ${cols}
from lake.data.bls.oews.nonmetro where ${where}`);
  const areas = rows
    .map((r): Area => {
      const kind = r.kind === "metro" || r.kind === "nonmetro" ? r.kind : "territory";
      return { ...r, kind };
    })
    .toSorted((a, b) => b.jobs - a.jobs);
  const metros = areas.filter((a) => a.kind === "metro");
  if (metros.length < 2) throw new Error(`Too few metros for May ${String(YEAR)}`);
  const jobs = metros.map((a) => a.jobs);
  return {
    areas,
    fits: LEVELS.map((l) => fit(l.id, metros)),
    span: [Math.min(...jobs), Math.max(...jobs)],
  };
}

/** The fitted pay at a number of jobs. */
export const fitted = (f: Fit, jobs: number): number =>
  Math.exp(f.intercept + f.slope * Math.log(jobs));

/** What ten times the jobs goes with: "+20%". */
export const perTenfold = (f: Fit): string => `+${String(Math.round((10 ** f.slope - 1) * 100))}%`;

/** A metro's first city: "New York-Newark-Jersey City, NY-NJ" -> "New York". */
export const firstCity = (name: string): string =>
  (name.split(",")[0] ?? name).split("-")[0] ?? name;
