import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink } from "../../../palette";
import { LESS, MORE, SECTORS, loadYear } from "../data";
import { formatChange } from "../format";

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
  /** Lowest median first; ratio is median / national. */
  readonly sectors: readonly {
    readonly code: string;
    readonly median: number;
    readonly ratio: number;
  }[];
}

export interface Premium {
  /** Highest typical pay first. */
  readonly sectors: readonly Sector[];
  readonly jobs: readonly Job[];
}

/** A sector's short name, or its code should a new one appear. */
export const sectorName = (code: string): string => SECTORS.get(code) ?? code;

/** The colour of pay at `ratio` to national pay: neutral where it prints as 0%, neither more nor less. */
export const premiumColor = (ratio: number): string =>
  formatChange(ratio) === "0%" ? ink.mixed : ratio > 1 ? MORE : LESS;

/** Occupations found in nearly every sector, from the best paid down. */
const JOBS = [
  { code: "11-1021", name: "General managers" },
  { code: "43-1011", name: "Office supervisors" },
  { code: "49-9071", name: "Maintenance workers" },
  { code: "33-9032", name: "Security guards" },
];

export async function loadPremium(): Promise<Premium> {
  const year = await loadYear();
  const only = { by: "year", values: [year] };
  // The few occupations paid by the hour only (actors, musicians) have no annual median and drop out.
  const pairs = `with nation as (
  select occupation_code, annual_median_wage as national
  from lake.data.bls.oews.national_occupation
  where year = ${String(year)} and occupation_group = 'detailed' and annual_median_wage is not null
), pairs as (
  select sector_code as code, occupation_code as occupation, employment::double as jobs,
    annual_median_wage as median, national
  from lake.data.bls.oews.national_industry join nation using (occupation_code)
  where year = ${String(year)} and industry_level = 'sector'
    and employment is not null and annual_median_wage is not null
)`;
  const [sectors, jobRows] = await Promise.all([
    fetched<{
      code: Utf8;
      jobs: Float64;
      occupations: Int32;
      mix: Float64;
      paid: Float64;
      premium: Float64;
      above: Float64;
    }>(
      `${pairs}
select code, sum(jobs) as jobs, count(*)::int as occupations,
  round(exp(sum(jobs * ln(national)) / sum(jobs)), -2) as mix,
  round(exp(sum(jobs * ln(median)) / sum(jobs)), -2) as paid,
  exp(sum(jobs * ln(median / national)) / sum(jobs)) as premium,
  sum(if(median > national, jobs, 0)) / sum(jobs) as above
from pairs group by code order by paid desc`,
      only,
    ),
    fetched<{
      occupation: Utf8;
      code: Utf8;
      median: Float64;
      national: Float64;
      ratio: Float64;
    }>(
      `${pairs}
select occupation, code, median, national, median / national as ratio from pairs
where occupation in (${JOBS.map((j) => `'${j.code}'`).join(", ")}) order by median`,
      only,
    ),
  ]);
  if (sectors.length === 0) throw new Error(`No sector rows for May ${String(year)}`);
  return {
    sectors: sectors.map((s) => ({ ...s, name: sectorName(s.code) })),
    jobs: JOBS.flatMap((job) => {
      const rows = jobRows.filter((r) => r.occupation === job.code);
      return rows[0] ? [{ ...job, national: rows[0].national, sectors: rows }] : [];
    }),
  };
}
