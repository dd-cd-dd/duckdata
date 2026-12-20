import { palette } from "../../../palette";
import { SECTORS, loadNational, type YearRow } from "../data";

/** One series of the chart: the all-industry total, or one private NAICS sector. */
export interface Pair {
  /** NAICS sector code ("51", "31-33"); "10" for the total. */
  readonly code: string;
  /** A short name that fits a small panel; `full` is the published one. */
  readonly name: string;
  readonly full: string;
  /** Annual average establishments and jobs, one per year of `Sizes.years`. */
  readonly establishments: readonly number[];
  readonly jobs: readonly number[];
  /** Indexes into `years` where a reclassification starts; the lines break just before each. */
  readonly breaks: readonly number[];
  /**
   * Establishments and jobs as an index of the first year (= 100), linked across each break: the
   * year a reclassification starts is taken to change nothing, so the step it made is left out.
   */
  readonly establishmentsIndex: readonly number[];
  readonly jobsIndex: readonly number[];
  /** Jobs per establishment, last year over first, chained across any break: 0.29 is −71%. */
  readonly change: number;
}

export interface Sizes {
  readonly years: readonly number[];
  /** Every ownership and industry: the national total row. */
  readonly total: Pair;
  /** The 19 private sectors (Unclassified, 99, left out), most shrunk first. */
  readonly sectors: readonly Pair[];
  /** Private jobs per establishment in the last year if every sector had kept its first-year size. */
  readonly mixOnly: number;
  /** Private jobs per establishment in the last year, from the sectors' own rows. */
  readonly privateLast: number;
}

/** About 500k household employers moved from 8141 (in sector 81) to 6241 (in 62) in 2013. */
const BREAKS: Readonly<Record<string, number>> = { "62": 2013, "81": 2013 };

/** The national total and the 19 private sectors of the shared national read, every year. */
export async function loadSizes(): Promise<Sizes> {
  const rows = (await loadNational()).rows.filter(
    (r) => r.level === "total" || r.level === "sector",
  );
  const years = [...new Set(rows.map((r) => r.year))].sort((a, b) => a - b);
  const byCode = new Map<string, YearRow[]>();
  for (const r of rows) byCode.set(r.code, [...(byCode.get(r.code) ?? []), r]);
  const pair = (code: string): Pair => {
    const series = byCode.get(code) ?? [];
    const first = series[0];
    if (first === undefined || series.length !== years.length)
      throw new Error(`national_annual does not have industry ${code} in every year`);
    const establishments = series.map((r) => r.establishments);
    const jobs = series.map((r) => r.jobs);
    if (establishments.some((v) => !(v > 0)))
      throw new Error(`industry ${code} has a year without establishments`);
    const at = BREAKS[code];
    const breaks = at === undefined ? [] : [years.indexOf(at)].filter((i) => i > 0);
    const link = (v: readonly number[]) => {
      let scale = 100 / (v[0] ?? 1);
      return v.map((s, i) => {
        if (breaks.includes(i)) scale *= (v[i - 1] ?? 1) / s;
        return s * scale;
      });
    };
    const establishmentsIndex = link(establishments);
    const jobsIndex = link(jobs);
    const last = years.length - 1;
    return {
      code,
      name: SECTORS[code] ?? first.name,
      full: first.name,
      establishments,
      jobs,
      breaks,
      establishmentsIndex,
      jobsIndex,
      change: (jobsIndex[last] ?? 0) / (establishmentsIndex[last] ?? 1),
    };
  };
  const sectors = [...byCode.keys()]
    .filter((code) => code !== "10")
    .map(pair)
    .sort((a, b) => a.change - b.change);
  const sum = (v: (p: Pair) => number) => sectors.reduce((s, p) => s + v(p), 0);
  const last = years.length - 1;
  const firstSize = (p: Pair) => (p.jobs[0] ?? 0) / (p.establishments[0] ?? 1);
  return {
    years,
    total: { ...pair("10"), name: "All workplaces" },
    sectors,
    mixOnly: sum((p) => p.jobs[last] ?? 0) / sum((p) => (p.jobs[last] ?? 0) / firstSize(p)),
    privateLast: sum((p) => p.jobs[last] ?? 0) / sum((p) => p.establishments[last] ?? 0),
  };
}

/** The jobs line's colour, as jobs are drawn all down the page; establishments take the primary ink. */
export const JOBS = palette.categorical[0];
/** How solid the band between the two lines is, in the colour of the one that grew more. */
export const BAND = { smaller: 0.25, bigger: 0.6 } as const;

/** Jobs per establishment: 12.9, 5.3. */
export const formatSize = (v: number): string => v.toFixed(1);
