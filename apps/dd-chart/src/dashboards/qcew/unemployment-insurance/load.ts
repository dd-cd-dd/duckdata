import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { palette } from "../../../palette";
import { loadNational, type YearRow } from "../data";

/** One year of private wages and the unemployment-insurance tax on them, for a state or the US */
export type Tax = Pick<YearRow, "year" | "wages" | "taxable" | "contributions" | "jobs">;

export interface State {
  readonly code: string;
  readonly name: string;
  readonly first: Tax;
  readonly last: Tax;
}

export interface Insurance {
  /** The US private total in every year with UI figures, first to last. */
  readonly nation: readonly Tax[];
  /** Years in `nation` whose average private jobs were fewer than the year before. */
  readonly fell: readonly number[];
  /** The 50 states and DC in the first and the latest year, highest latest taxable share first. */
  readonly states: readonly State[];
}

/** Taxable wages as a fraction of all wages. */
export const share = (t: Tax): number => t.taxable / t.wages;
/** Employer contributions per $100 of wages. */
export const rate = (t: Tax): number => (100 * t.contributions) / t.wages;

/** The latest taxable share as a fraction of the first: 1 held, 0.5 halved. */
export const kept = (s: State): number => share(s.last) / share(s.first);
/**
 * The two camps and the states between them, by what they kept: at least nine tenths, or no more than
 * two thirds. Ordered by the share lost, so dark is the most lost; the scale starts well above 0, as
 * the lines are thin, and stops short of its near black, where the US line would be lost among them.
 */
export const CAMPS = [
  { label: "90% or more", from: 0.9, color: palette.sequential.continuous(0.45) },
  { label: "between", from: 2 / 3 + 1e-9, color: palette.sequential.continuous(0.85) },
  { label: "two thirds or less", from: 0, color: palette.sequential.continuous(1.25) },
] as const;
export const campOf = (s: State): (typeof CAMPS)[number] =>
  CAMPS.find((c) => kept(s) >= c.from) ?? CAMPS[2];
/** Taxable wages per average job. */
export const taxablePerJob = (t: Tax): number => t.taxable / t.jobs;
/** Wages per average job. */
export const payPerJob = (t: Tax): number => t.wages / t.jobs;

/** The two highest local peaks of contributions per $100 of wages, in year order. */
export function peaks(nation: readonly Tax[]): Tax[] {
  return nation
    .filter((t, i) => {
      const [before, after] = [nation[i - 1], nation[i + 1]];
      return (
        before !== undefined &&
        after !== undefined &&
        rate(t) >= rate(before) &&
        rate(t) >= rate(after)
      );
    })
    .sort((a, b) => rate(b) - rate(a))
    .slice(0, 2)
    .sort((a, b) => a.year - b.year);
}

/**
 * The private total of the shared national read every year, then of state_annual in just the
 * first and the latest year with UI figures (two files, four measure columns, about 3 MB). Both UI
 * columns are 0 on every row before 2001, so the first year is found, not assumed.
 */
export async function loadInsurance(): Promise<Insurance> {
  const national = (await loadNational()).rows.filter((r) => r.level === "ownership_total");
  const start = national.findIndex((r) => r.taxable > 0 && r.contributions > 0);
  const nation = national.slice(start);
  const [head, tail] = [nation[0], nation.at(-1)];
  if (start < 0 || head === undefined || tail === undefined)
    throw new Error("national_annual has no private unemployment-insurance figures");
  const fell = nation.flatMap((t, i) =>
    t.jobs < (national[start + i - 1]?.jobs ?? -Infinity) ? [t.year] : [],
  );

  const rows = await query<{
    code: Utf8;
    name: Utf8;
    year: Int32;
    wages: Float64;
    taxable: Float64;
    contributions: Float64;
    jobs: Float64;
  }>(
    `select area_code as code, area_name as name, year::int as year, total_wages::double as wages,
  ui_taxable_wages::double as taxable, ui_contributions::double as contributions,
  avg_employment::double as jobs
from lake.data.bls.qcew.state_annual
where year in (${String(head.year)}, ${String(tail.year)}) and ownership = 'private'
  and aggregation_level = 'ownership_total' and in_us_total and total_wages > 0
  and ui_taxable_wages is not null and ui_contributions is not null and avg_employment is not null`,
  );
  const byCode = new Map<string, { name: string; first?: Tax; last?: Tax }>();
  for (const { code, name, ...tax } of rows) {
    const entry = byCode.get(code) ?? { name };
    byCode.set(code, tax.year === head.year ? { ...entry, first: tax } : { ...entry, last: tax });
  }
  const states = [...byCode].flatMap(([code, { name, first, last }]) =>
    first === undefined || last === undefined ? [] : [{ code, name, first, last }],
  );
  if (states.length < 50)
    throw new Error(`state_annual has both years for only ${String(states.length)} states`);
  return { nation, fell, states: states.sort((a, b) => share(b.last) - share(a.last)) };
}
