import { ink, plotly } from "../../../palette";
import { EDUCATION_HEALTH, MANUFACTURING, loadAnnual, shortName } from "../data";
import { formatJobs, formatPercent } from "../format";

/** Share of all nonfarm jobs, or the number of jobs. */
export type Measure = "share" | "jobs";

/** One of the 11 supersectors, with a value for every year of `Mix.years`. */
export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly short: string;
  /** Colour for the two sectors the story is about, grey for the rest. */
  readonly color: string;
  readonly highlight: boolean;
  readonly jobs: readonly number[];
  /** jobs / the sum of the 11 sectors that year. */
  readonly share: readonly number[];
  /** 1 = the most jobs that year. */
  readonly rank: readonly number[];
}

/** The first year `by` had more jobs than manufacturing; each did so once and stayed ahead. */
interface Overtake {
  readonly year: number;
  readonly by: Sector;
}

export interface Mix {
  /** Every year from the first to the last, consecutive. */
  readonly years: readonly number[];
  readonly sectors: readonly Sector[];
  /** The sum of the 11 sectors each year: total nonfarm, to within each average's rounding. */
  readonly totals: readonly number[];
  readonly manufacturing: Sector;
  /** In year order. */
  readonly overtakes: readonly Overtake[];
}

/** The factory and the clinic; plotly's red and blue pass the CVD checks as a pair on white. */
const HIGHLIGHT: ReadonlyMap<string, string> = new Map([
  [MANUFACTURING, plotly.categorical[1]],
  [EDUCATION_HEALTH, plotly.categorical[0]],
]);

/**
 * The 11 supersectors' annual jobs, 1939 on: the one level whose jobs sum to total nonfarm. Shares
 * are of the sum of the 11, since each annual average is rounded on its own.
 */
export async function loadMix(): Promise<Mix> {
  const rows = (await loadAnnual()).filter((r) => r.level === 2);
  const first = Math.min(...rows.map((r) => r.year));
  const last = Math.max(...rows.map((r) => r.year));
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const byCode = new Map<string, { name: string; jobs: (number | undefined)[] }>();
  for (const row of rows) {
    const sector = byCode.get(row.code) ?? { name: row.name, jobs: years.map(() => undefined) };
    sector.jobs[row.year - first] = row.jobs;
    byCode.set(row.code, sector);
  }
  const raw = [...byCode].map(([code, { name, jobs }]) => {
    const full = jobs.filter((v) => v !== undefined);
    if (full.length !== years.length)
      throw new Error(`${name} has ${String(full.length)} of ${String(years.length)} years`);
    return { code, name, jobs: full };
  });
  const totals = years.map((_, i) => raw.reduce((sum, s) => sum + (s.jobs[i] ?? 0), 0));
  const ranks = years.map((_, i) =>
    raw.map((s) => s.jobs[i] ?? 0).map((v, _, all) => 1 + all.filter((w) => w > v).length),
  );
  const sectors: Sector[] = raw.map((s, k) => ({
    ...s,
    short: shortName(s.code, s.name),
    color: HIGHLIGHT.get(s.code) ?? ink.axis,
    highlight: HIGHLIGHT.has(s.code),
    share: s.jobs.map((v, i) => v / (totals[i] ?? 1)),
    rank: ranks.map((r) => r[k] ?? 0),
  }));
  const manufacturing = sectors.find((s) => s.code === MANUFACTURING);
  if (manufacturing === undefined) throw new Error("No manufacturing row in the supersectors");
  const overtakes = sectors
    .flatMap((by) => {
      const i = years.findIndex((_, i) => (by.jobs[i] ?? 0) > (manufacturing.jobs[i] ?? 0));
      return by === manufacturing || i <= 0 ? [] : [{ year: years[i] ?? 0, by }];
    })
    .toSorted((a, b) => a.year - b.year);
  return { years, sectors, totals, manufacturing, overtakes };
}

/** "30.8%" or "27.3M". */
export const formatValue = (value: number, measure: Measure): string =>
  measure === "share" ? formatPercent(value) : formatJobs(value);

const ORDINALS = ["", "largest", "second", "third", "fourth", "fifth", "sixth", "seventh"];
/** "largest", "sixth", "11th". */
export const ordinal = (rank: number): string => ORDINALS[rank] ?? `${String(rank)}th`;
