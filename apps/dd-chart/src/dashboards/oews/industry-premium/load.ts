import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { SECTORS, loadYear } from "../data";

/**
 * One NAICS sector, summed over its detailed occupations that have a published annual median both
 * in the sector and nationally. "Typical pay" is the job-weighted geometric mean of occupation
 * medians, so paid = mix x premium exactly, and the two effects compare on one log axis.
 */
export interface Sector {
  readonly code: string;
  readonly name: string;
  readonly jobs: number;
  readonly occupations: number;
  /** What the sector would pay if every occupation in it earned its national median, to $100. */
  readonly mix: number;
  /** What it pays those same occupations: the same mean over the sector's own medians, to $100. */
  readonly paid: number;
  /** paid / mix, unrounded: the job-weighted ratio to the national median for the same job. */
  readonly premium: number;
  /** Share of the sector's jobs in occupations it pays above their national median. */
  readonly above: number;
}

/** One occupation's median in each sector that publishes it, against its national median. */
export interface Job {
  readonly code: string;
  readonly name: string;
  readonly national: number;
  /** Lowest median first. */
  readonly sectors: readonly { readonly code: string; readonly median: number }[];
}

export interface Premium {
  /** Highest typical pay first. */
  readonly sectors: readonly Sector[];
  readonly jobs: readonly Job[];
  /**
   * Both charts' x domains, as [low, high] pay and [low, high] ratio to the national median, padded
   * and widened to one log width, so a length means the same percentage in each.
   */
  readonly domains: {
    readonly pay: readonly [number, number];
    readonly ratio: readonly [number, number];
  };
}

/** Occupations found in nearly every sector, from the best paid down. */
export const JOBS: readonly { readonly code: string; readonly name: string }[] = [
  { code: "11-1021", name: "General managers" },
  { code: "43-1011", name: "Office supervisors" },
  { code: "49-9071", name: "Maintenance workers" },
  { code: "33-9032", name: "Security guards" },
];

// Detailed occupations with a national annual median, joined to the same occupation in each
// sector. Two measure columns of one national_industry file (~0.9 MB) and the 0.1 MB
// national_occupation file; the five hourly-only occupations (actors, musicians) have no annual
// median and drop out.
const pairs = (year: string) => `with nation as (
  select occupation_code, annual_median_wage as national
  from lake.data.bls.oews.national_occupation
  where year = ${year} and occupation_group = 'detailed'
    and annual_median_wage is not null
), pairs as (
  select i.sector_code as code, i.occupation_code as occupation,
    i.employment::double as jobs, i.annual_median_wage as median, n.national
  from lake.data.bls.oews.national_industry i join nation n using (occupation_code)
  where i.year = ${year} and i.industry_level = 'sector' and i.occupation_group = 'detailed'
    and i.employment is not null and i.annual_median_wage is not null
)`;

export async function loadPremium(): Promise<Premium> {
  const year = String(await loadYear());
  const [sectorRows, jobRows] = await Promise.all([
    query<{
      code: Utf8;
      jobs: Float64;
      occupations: Int32;
      mix: Float64;
      paid: Float64;
      premium: Float64;
      above: Float64;
    }>(`${pairs(year)}
select code, sum(jobs) as jobs, count(*)::int as occupations,
  round(exp(sum(jobs * ln(national)) / sum(jobs)), -2) as mix,
  round(exp(sum(jobs * ln(median)) / sum(jobs)), -2) as paid,
  exp(sum(jobs * (ln(median) - ln(national))) / sum(jobs)) as premium,
  sum(case when median > national then jobs else 0 end) / sum(jobs) as above
from pairs group by code`),
    query<{ occupation: Utf8; code: Utf8; median: Float64; national: Float64 }>(
      `${pairs(year)}
select occupation, code, median, national from pairs
where occupation in (${JOBS.map((j) => `'${j.code}'`).join(", ")})`,
    ),
  ]);
  if (sectorRows.length === 0) throw new Error(`No sector rows for May ${year}`);
  const sectors = sectorRows
    .map((r): Sector => ({ ...r, name: SECTORS.get(r.code) ?? r.code }))
    .toSorted((a, b) => b.paid - a.paid);
  const jobs = JOBS.flatMap((j): Job[] => {
    const rows = jobRows.filter((r) => r.occupation === j.code);
    const first = rows[0];
    if (first === undefined) return [];
    return [
      {
        ...j,
        national: first.national,
        sectors: rows
          .map((r) => ({ code: r.code, median: r.median }))
          .toSorted((a, b) => a.median - b.median),
      },
    ];
  });
  const pays = sectors.flatMap((s) => [s.mix, s.paid]);
  const ratios = jobs.flatMap((j) => j.sectors.map((s) => s.median / j.national));
  const pay: readonly [number, number] = [Math.min(...pays) * 0.94, Math.max(...pays) * 1.04];
  const ratio: readonly [number, number] = [Math.min(...ratios) * 0.96, Math.max(...ratios) * 1.04];
  const span = Math.max(pay[1] / pay[0], ratio[1] / ratio[0]);
  return {
    sectors,
    jobs,
    domains: { pay: [pay[0], pay[0] * span], ratio: [ratio[0], ratio[0] * span] },
  };
}
