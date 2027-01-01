import { palette } from "../../../palette";
import { SECTORS, loadNational } from "../data";

/** One series of the chart: the all-industry total, or one private NAICS sector. */
export interface Pair {
  /** NAICS sector code ("51", "31-33"); "10" for the total. */
  readonly code: string;
  /** A short name that fits a small panel; `full` is the published one. */
  readonly name: string;
  readonly full: string;
  /** Annual averages, one per year of `Sizes.years`, and jobs per establishment. */
  readonly establishments: readonly number[];
  readonly jobs: readonly number[];
  readonly sizes: readonly number[];
  /** Indexes into `years` where a reclassification starts; the lines break just before each. */
  readonly breaks: readonly number[];
  /** Each as an index of the first year (= 100), taking a break to change nothing in its year. */
  readonly establishmentsIndex: readonly number[];
  readonly jobsIndex: readonly number[];
  /** Jobs per establishment, last year over first, less any break's step: −0.71 is −71%. */
  readonly change: number;
}

export interface Sizes {
  readonly years: readonly number[];
  /** Every ownership and industry: the national total row. */
  readonly total: Pair;
  /** The private sectors, most shrunk first. */
  readonly sectors: readonly Pair[];
}

/** About 500K household employers moved from 8141 (in sector 81) to 6241 (in 62) in 2013. */
const BREAKS: Readonly<Record<string, number>> = { "62": 2013, "81": 2013 };

export async function loadSizes(): Promise<Sizes> {
  const { latest, rows } = await loadNational();
  const all = rows.filter((r) => r.level === "total");
  const sectors = rows.filter((r) => r.level === "sector");
  const years = all.map((r) => r.year);
  const pair = (code: string, series: typeof rows): Pair => {
    if (series.length !== years.length)
      throw new Error(`national_annual does not have industry ${code} in every year`);
    const full = series[0]?.name ?? code;
    const breaks = years.flatMap((year, i) => (year === BREAKS[code] ? [i] : []));
    const index = (values: readonly number[]) => {
      let scale = 100 / (values[0] ?? 1);
      return values.map((v, i) => {
        if (breaks.includes(i)) scale *= (values[i - 1] ?? v) / v;
        return v * scale;
      });
    };
    const establishments = series.map((r) => r.establishments);
    const jobs = series.map((r) => r.jobs);
    const sizes = series.map((r) => r.jobs / r.establishments);
    return {
      code,
      name: SECTORS[code] ?? full,
      full,
      establishments,
      jobs,
      sizes,
      breaks,
      establishmentsIndex: index(establishments),
      jobsIndex: index(jobs),
      change: (index(sizes).at(-1) ?? 100) / 100 - 1,
    };
  };
  return {
    years,
    total: pair("10", all),
    sectors: sectors
      .filter((r) => r.year === latest)
      .map(({ code }) =>
        pair(
          code,
          sectors.filter((r) => r.code === code),
        ),
      )
      .sort((a, b) => a.change - b.change),
  };
}

/** The jobs line's colour, as jobs are drawn all down the page; establishments take the primary ink. */
export const JOBS = palette.categorical[0];
/** How solid the band between the two lines is, in the colour of the one that grew more. */
export const BAND = { smaller: 0.25, bigger: 0.6 } as const;

/** Jobs per establishment: 12.9, 5.3. */
export const formatSize = (v: number): string => v.toFixed(1);
