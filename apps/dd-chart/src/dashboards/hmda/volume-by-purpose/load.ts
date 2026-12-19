import type { Int64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";
import type { Year } from "../data";

/** A band of the stack: one loan purpose, or the small ones folded together. */
export interface Purpose {
  readonly key: "purchase" | "refinance" | "cashout" | "other";
  readonly label: string;
  /** What the band counts, for the key and the table's header. */
  readonly gloss: string;
  readonly fill: string;
  /** The loans.loan_purpose labels it counts. */
  readonly codes: readonly string[];
}

/**
 * The stack, bottom to top: home purchase on the floor so its steadiness reads against a fixed
 * baseline, plain refinancing straight on top of it (purchase barely moves, so refinancing's floor
 * is nearly flat and its swing reads as its own), cash-out refinancing next and the small purposes
 * as a grey cap. Validated on white: every adjacent pair clears ΔE 15 for normal vision and 8
 * under CVD (worst: red to orange, 13.3 deutan).
 */
export const PURPOSES: readonly Purpose[] = [
  {
    key: "purchase",
    label: "Home purchase",
    gloss: "Loans to buy a home",
    fill: palette.categorical[0],
    codes: ["home_purchase"],
  },
  {
    key: "refinance",
    label: "Refinance",
    gloss: "Refinancing that takes out no more than is owed",
    fill: palette.categorical[2],
    codes: ["refinancing"],
  },
  {
    key: "cashout",
    label: "Cash-out refinance",
    gloss: "Refinancing that takes out cash; where it starts is each lender's own rule",
    fill: palette.categorical[1],
    codes: ["cash_out_refinancing"],
  },
  {
    key: "other",
    label: "Home improvement, other",
    gloss: "Home improvement, other purposes, and the few loans with no purpose given",
    fill: ink.mixed,
    codes: ["home_improvement", "other_purpose", "not_applicable"],
  },
];
export const REFINANCE = PURPOSES.findIndex((p) => p.key === "refinance");

/** One activity year's originated loans, by band in PURPOSES order. */
export interface Originations {
  readonly bands: readonly number[];
  readonly total: number;
  /** Originations filed with loan_purpose 'not_applicable', counted in the grey band. */
  readonly unstated: number;
}

/** A year of the filers table, and its originations once they are read. */
export interface Column extends Year {
  readonly originations: Originations | undefined;
}

/**
 * The order the years are read in: the two busiest first, then the quietest, so the wave and its
 * collapse are on screen after three reads; then the rest newest first.
 */
export function readingOrder(years: readonly Year[]): number[] {
  const busiest = years.toSorted((a, b) => b.records - a.records);
  const first = [busiest[0], busiest[1], busiest.at(-1)].flatMap((y) => (y ? [y.year] : []));
  const rest = years.map((y) => y.year).toSorted((a, b) => b - a);
  return [...new Set([...first, ...rest])];
}

/**
 * One year's originated loans by purpose: that year's action_taken and loan_purpose, about 10 MiB.
 * Originated only: a purchased record can be the same loan as another lender's origination.
 */
export async function loadOriginations(year: number): Promise<Originations> {
  const rows = await fetched<{ purpose: Utf8; n: Int64 }>(
    `select loan_purpose as purpose, count(*) as n
from lake.data.ffiec.hmda.loans
where activity_year = ${String(year)} and action_taken = 'originated'
group by all`,
    { by: "activity_year", values: [year] },
  );
  const bands = PURPOSES.map(() => 0);
  let unstated = 0;
  for (const row of rows) {
    const b = PURPOSES.findIndex((p) => p.codes.includes(row.purpose));
    if (b < 0) throw new Error(`${String(year)} has originations with loan_purpose ${row.purpose}`);
    bands[b] = (bands[b] ?? 0) + Number(row.n);
    if (row.purpose === "not_applicable") unstated += Number(row.n);
  }
  return { bands, total: bands.reduce((a, b) => a + b, 0), unstated };
}
