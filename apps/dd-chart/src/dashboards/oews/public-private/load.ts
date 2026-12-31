import type { Float64, Utf8 } from "apache-arrow";
import { fetched, type Row } from "../../../access";
import { loadYear, median } from "../data";

/** The public side of the comparison: government is the sum of the other three, never added to them. */
export type Side = "government" | "federal" | "state" | "local";
export const SIDES: readonly { readonly value: Side; readonly label: string }[] = [
  { value: "government", label: "All government" },
  { value: "federal", label: "Federal" },
  { value: "state", label: "State" },
  { value: "local", label: "Local" },
];

/** A detailed occupation on one public side; medians are annual pay in nominal USD. */
type Columns = Readonly<{
  side: Utf8;
  code: Utf8;
  name: Utf8;
  publicJobs: Float64;
  privateJobs: Float64;
  publicMedian: Float64;
  privateMedian: Float64;
  /** publicMedian / privateMedian: 1.25 is government paying 25% more. */
  ratio: Float64;
}>;

export interface Sector {
  /** By private median, lowest first. */
  readonly occupations: readonly Row<Columns>[];
  /** The median ratio among occupations paid about `pay` by private employers. */
  readonly trend: readonly { readonly pay: number; readonly ratio: number }[];
}

/**
 * The trend takes occupations within ±WINDOW in ln(pay), about ±22%, at STEPS + 1 points. A point
 * with fewer than MIN_IN_WINDOW is not drawn, so the sparse ends do not swing on a handful of dots.
 */
const WINDOW = 0.2;
const STEPS = 80;
const MIN_IN_WINDOW = 12;

/**
 * Every detailed occupation's median pay on each public side against its private median, in the
 * latest May. Fewer than 1,000 jobs on either side would make it a ratio of two noisy medians.
 */
export async function loadSectors(): Promise<Readonly<Record<Side, Sector>>> {
  const year = await loadYear();
  const rows = await fetched<Columns>(
    `select p.ownership as side, occupation_code as code, p.occupation_name as name,
  p.employment::double as "publicJobs", q.employment::double as "privateJobs",
  p.annual_median_wage as "publicMedian", q.annual_median_wage as "privateMedian",
  p.annual_median_wage / q.annual_median_wage as ratio
from lake.data.bls.oews.national_ownership p
  join lake.data.bls.oews.national_ownership q using (year, naics_code, occupation_code)
where year = ${String(year)} and naics_code = '000000' and p.occupation_group = 'detailed'
  and p.ownership <> 'private' and q.ownership = 'private'
  and p.employment >= 1000 and q.employment >= 1000 and ratio is not null
order by q.annual_median_wage`,
    { by: "year", values: [year] },
  );

  const sector = (side: Side): Sector => {
    const occupations = rows.filter((r) => r.side === side);
    const lowest = occupations[0]?.privateMedian ?? 1;
    const highest = occupations.at(-1)?.privateMedian ?? 1;
    const trend = Array.from({ length: STEPS + 1 }, (_, i) => {
      const pay = lowest * (highest / lowest) ** (i / STEPS);
      const near = occupations.filter((o) => Math.abs(Math.log(o.privateMedian / pay)) <= WINDOW);
      return { pay, ratio: median(near.map((o) => o.ratio)), n: near.length };
    }).filter((p) => p.n >= MIN_IN_WINDOW);
    return { occupations, trend };
  };
  return {
    government: sector("government"),
    federal: sector("federal"),
    state: sector("state"),
    local: sector("local"),
  };
}
