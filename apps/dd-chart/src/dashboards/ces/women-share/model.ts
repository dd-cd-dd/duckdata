import { NONFARM, loadAnnual } from "../data";

/** The year the counterfactual holds the industry mix at: where the two charts split their story. */
export const BASE = 1990;

/** A supersector in one year. */
export interface Point {
  readonly year: number;
  /** Women's share of its jobs, 0 to 1. */
  readonly women: number;
  /** Its share of all jobs. */
  readonly jobs: number;
}

/** Women's share of all payroll jobs in one year. */
export interface Year {
  readonly year: number;
  readonly total: number;
  /** The same with every supersector held at its BASE share of all jobs. */
  readonly fixed: number;
}

/** The years compared in the table and tooltips. */
type Marks<T> = readonly [first: T, base: T, latest: T];
function marks<T extends { readonly year: number }>(points: readonly T[]): Marks<T> {
  const [first, base, latest] = [points[0], points.find((p) => p.year === BASE), points.at(-1)];
  if (first === undefined || base === undefined || latest === undefined)
    throw new Error(`Not every supersector has a count of women in ${String(BASE)}`);
  return [first, base, latest];
}

export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly points: readonly Point[];
  readonly marks: Marks<Point>;
}

export interface Lines {
  readonly years: readonly Year[];
  readonly marks: Marks<Year>;
  /** Fewest women first, in the latest year. */
  readonly sectors: readonly Sector[];
}

/**
 * Total nonfarm and the 11 supersectors, the only level that sums to it, over the years all twelve
 * have a count of women. The counterfactual meets the actual line in BASE and parts from it
 * elsewhere only by where the jobs were.
 */
export async function loadLines(): Promise<Lines> {
  const rows = (await loadAnnual()).flatMap(({ level, women, ...r }) =>
    (level === 0 || level === 2) && women !== null ? [{ ...r, women }] : [],
  );
  const base = rows.filter((r) => r.year === BASE);
  const nation = rows.filter(
    (r) => r.code === NONFARM && rows.filter((o) => o.year === r.year).length === base.length,
  );
  const sectors = base
    .filter((r) => r.code !== NONFARM)
    .map(({ code, name }) => {
      const own = rows.filter((r) => r.code === code);
      const points = nation.flatMap(({ year, jobs }) =>
        own
          .filter((r) => r.year === year)
          .map((r) => ({ year, women: r.women / r.jobs, jobs: r.jobs / jobs })),
      );
      return { code, name, points, marks: marks(points) };
    })
    .sort((a, b) => a.marks[2].women - b.marks[2].women);
  const years = nation.map(({ year, women, jobs }, i) => ({
    year,
    total: women / jobs,
    fixed: sectors.reduce((sum, s) => sum + s.marks[1].jobs * (s.points[i]?.women ?? 0), 0),
  }));
  return { years, marks: marks(years), sectors };
}
