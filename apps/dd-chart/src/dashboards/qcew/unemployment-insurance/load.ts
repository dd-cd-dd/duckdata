import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { palette } from "../../../palette";
import { loadNational, type YearRow } from "../data";
import { formatDollars, formatPercent } from "../format";

/** One year of private wages and the unemployment-insurance tax on them, for a state or the US. */
export type Tax = Pick<YearRow, "year" | "wages" | "taxable" | "contributions" | "jobs">;

/** A state, or the US, in the first and the latest year with UI figures. */
export interface Area {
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
  readonly us: Area;
  /** The 50 states and DC, highest latest taxable share first. */
  readonly states: readonly Area[];
}

/** Taxable wages as a fraction of all wages. */
export const share = (t: Tax): number => t.taxable / t.wages;
/** Employer contributions per $100 of wages. */
export const rate = (t: Tax): number => (100 * t.contributions) / t.wages;
/** The latest taxable share as a fraction of the first: 1 held, 0.5 halved. */
export const kept = (a: Area): number => share(a.last) / share(a.first);

/** What the tooltip and the table give for both years. */
export const MEASURES: readonly { readonly label: string; readonly show: (t: Tax) => string }[] = [
  { label: "Taxable share", show: (t) => formatPercent(share(t), 1) },
  { label: "Taxable wages per job", show: (t) => formatDollars(t.taxable / t.jobs) },
  { label: "Paid per $100 of wages", show: (t) => formatDollars(rate(t), 2) },
];

/**
 * States by the share they kept, dark the most lost. The scale starts well above 0, as the lines are
 * thin, and stops short of its near black, where the US line would be lost among them.
 */
export const CAMPS = [
  { label: "90% or more", from: 0.9, color: palette.sequential.continuous(0.45) },
  { label: "67–90%", from: 0.67, color: palette.sequential.continuous(0.85) },
  { label: "under 67%", from: 0, color: palette.sequential.continuous(1.25) },
] as const;

/**
 * The shared national read's private total, then every state's in its first and latest year. The UI
 * columns are 0 before 2001, so the first year is found, not assumed. The states are not `fetched`:
 * their totals are one small file of eleven, which DuckDB finds by its level.
 */
export async function loadInsurance(): Promise<Insurance> {
  const national = (await loadNational()).rows.filter((r) => r.level === "ownership_total");
  const nation = national.filter((r) => r.taxable > 0);
  const [first, last] = [nation[0], nation.at(-1)];
  if (first === undefined || last === undefined)
    throw new Error("national_annual has no private unemployment-insurance figures");
  const jobs = new Map(national.map((r) => [r.year, r.jobs]));
  const rows = await query<{
    code: Utf8;
    name: Utf8;
    year: Int32;
    wages: Float64;
    taxable: Float64;
    contributions: Float64;
    jobs: Float64;
  }>(`select area_code as code, area_name as name, year::int as year, total_wages::double as wages,
  ui_taxable_wages::double as taxable, ui_contributions::double as contributions,
  avg_employment::double as jobs
from lake.data.bls.qcew.state_annual
where year in (${String(first.year)}, ${String(last.year)}) and ownership = 'private'
  and aggregation_level = 'ownership_total' and in_us_total
order by ui_taxable_wages / total_wages desc`);
  return {
    nation,
    fell: nation.filter((r) => r.jobs < (jobs.get(r.year - 1) ?? 0)).map((r) => r.year),
    us: { code: "US", name: "United States", first, last },
    states: rows
      .filter((r) => r.year === last.year)
      .flatMap((r) => {
        const then = rows.find((o) => o.code === r.code && o.year === first.year);
        return then === undefined ? [] : [{ code: r.code, name: r.name, first: then, last: r }];
      }),
  };
}
