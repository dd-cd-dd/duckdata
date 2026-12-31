import { EDUCATION_HEALTH, MANUFACTURING, loadAnnual, shortName } from "../data";
import { formatJobs, formatPercent } from "../format";

/** Share of all nonfarm jobs, or the number of jobs. */
export type Measure = "share" | "jobs";

/** One of the 11 supersectors, with a value for every year of `Mix.years`. */
export interface Sector {
  readonly code: string;
  readonly short: string;
  /** One of the two sectors the story is about, drawn in its page-wide colour; the rest are grey. */
  readonly highlight: boolean;
  readonly jobs: readonly number[];
  /** jobs / the sum of the 11 sectors that year. */
  readonly share: readonly number[];
}

export interface Mix {
  readonly years: readonly number[];
  readonly sectors: readonly Sector[];
  /** The sum of the 11 sectors each year: total nonfarm, to within each average's rounding. */
  readonly totals: readonly number[];
  readonly manufacturing: Sector;
  /** The first year `by` had more jobs than manufacturing; each did so once and stayed ahead. */
  readonly overtakes: readonly { readonly year: number; readonly by: Sector }[];
}

/** The 11 supersectors' annual jobs, 1939 on: the one level whose jobs sum to total nonfarm. */
export async function loadMix(): Promise<Mix> {
  // In order of industry, then year.
  const rows = (await loadAnnual()).filter((r) => r.level === 2);
  const years = [...new Set(rows.map((r) => r.year))];
  const totals = years.map((year) =>
    rows.reduce((sum, r) => (r.year === year ? sum + r.jobs : sum), 0),
  );
  const sectors = [...new Set(rows.map((r) => r.code))].map((code): Sector => {
    const own = rows.filter((r) => r.code === code);
    if (own.length !== years.length)
      throw new Error(`${code} has ${String(own.length)} of ${String(years.length)} years`);
    return {
      code,
      short: shortName(code, own[0]?.name ?? code),
      highlight: code === MANUFACTURING || code === EDUCATION_HEALTH,
      jobs: own.map((r) => r.jobs),
      share: own.map((r, i) => r.jobs / (totals[i] ?? 1)),
    };
  });
  const manufacturing = sectors.find((s) => s.code === MANUFACTURING);
  if (manufacturing === undefined) throw new Error("No manufacturing row in the supersectors");
  const overtakes = sectors.flatMap((by) => {
    const i = by.jobs.findIndex((jobs, i) => jobs > (manufacturing.jobs[i] ?? 0));
    return i > 0 ? [{ year: years[i] ?? 0, by }] : [];
  });
  return { years, sectors, totals, manufacturing, overtakes };
}

/** "30.8%" or "27.3M". */
export const formatValue = (value: number, measure: Measure): string =>
  measure === "share" ? formatPercent(value) : formatJobs(value);
