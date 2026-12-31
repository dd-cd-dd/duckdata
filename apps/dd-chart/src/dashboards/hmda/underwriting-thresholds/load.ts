import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { loadLatestYear } from "../data";

/** One stretch of a ratio, in percent, and the applications whose ratio fell in it. */
export interface Bin {
  readonly lo: number;
  /** Infinity for DTI over 60%, whose density is therefore 0. */
  readonly hi: number;
  /** How the tooltip and the table name it: "49% (49.0 to 49.9)". */
  readonly name: string;
  readonly applications: number;
  /** The share of `applications` denied, 0 to 1. */
  readonly denied: number;
  /** Of `applications`, those filed at exactly `hi`; 0 for DTI, which is published in bands. */
  readonly exact: number;
}

/** Applications per percentage point, so that bins of unequal width compare fairly. */
export const density = (b: Bin): number => b.applications / (b.hi - b.lo);

/** A line a loan program draws, and what draws it. */
export interface Limit {
  readonly at: number;
  readonly gloss: string;
}

export const DTI_LIMITS: readonly Limit[] = [
  { at: 43, gloss: "FHA's standard limit, and the Qualified Mortgage cap until 2021" },
  { at: 45, gloss: "Fannie Mae's and Freddie Mac's limit without their software" },
  { at: 50, gloss: "Fannie Mae's and Freddie Mac's ceiling with their software" },
];

export const CLTV_LIMITS: readonly Limit[] = [
  { at: 80, gloss: "Above 80, a conventional loan needs mortgage insurance" },
  { at: 85, gloss: "A step in mortgage-insurance pricing" },
  { at: 90, gloss: "A step in mortgage-insurance pricing" },
  { at: 95, gloss: "An insurance step, and Fannie Mae's and Freddie Mac's usual maximum" },
  { at: 96.5, gloss: "FHA's maximum: 3.5% down" },
  { at: 97, gloss: "Fannie Mae's and Freddie Mac's low-down-payment maximum" },
  { at: 100, gloss: "VA and USDA loans: nothing down" },
];

/**
 * The public file's DTI bands. It cuts 36 to 49 down to whole points, so 42 is 42.0 to 42.9, just
 * under the line at 43, and 50%-60% includes 60, so it is 11 points wide.
 */
const DTI_BANDS = new Map<string, Pick<Bin, "lo" | "hi" | "name">>([
  ["<20%", { lo: 0, hi: 20, name: "Under 20%" }],
  ["20%-<30%", { lo: 20, hi: 30, name: "20% to under 30%" }],
  ["30%-<36%", { lo: 30, hi: 36, name: "30% to under 36%" }],
  ...Array.from({ length: 14 }, (_, i) => {
    const [lo, whole] = [36 + i, String(36 + i)];
    return [whole, { lo, hi: lo + 1, name: `${whole}% (${whole}.0 to ${whole}.9)` }] as const;
  }),
  ["50%-60%", { lo: 50, hi: 61, name: "50% to 60%" }],
  [">60%", { lo: 60, hi: Infinity, name: "Over 60%" }],
]);

/** The latest year's applications by each ratio, bins in order. */
export interface Underwriting {
  readonly year: number;
  readonly dti: readonly Bin[];
  readonly cltv: readonly Bin[];
}

/**
 * Only decided applications carry either ratio, and only a denied one has denial reasons. CLTV bins
 * are half a point, closed on their top, so a loan built to land on a line counts with the line.
 * Filed CLTVs run to 100 billion, so only 1.5 to 150 count, the filing guide's own warning range.
 */
export async function loadUnderwriting(): Promise<Underwriting> {
  const year = await loadLatestYear();
  const rows = await fetched<{
    band: Utf8;
    top: Float64;
    applications: Float64;
    denied: Float64;
    exact: Float64;
  }>(
    `select coalesce(debt_to_income_band, '') as band,
  coalesce(ceil(combined_loan_to_value_ratio * 2) / 2, 0)::double as top,
  count(*)::double as applications,
  count_if(denial_reasons_status = 'reported') / count(*) as denied,
  count_if(combined_loan_to_value_ratio * 2 = ceil(combined_loan_to_value_ratio * 2))::double as exact
from lake.data.ffiec.hmda.underwriting
where activity_year = ${String(year)}
group by grouping sets ((debt_to_income_band), (ceil(combined_loan_to_value_ratio * 2) / 2))
having band not in ('not_applicable', 'exempt', '') or top between 1.5 and 150
order by top`,
    { by: "activity_year", values: [year] },
  );
  return {
    year,
    dti: rows
      .filter((row) => row.band !== "")
      .map((row) => {
        const band = DTI_BANDS.get(row.band);
        if (band === undefined) throw new Error(`unknown DTI band ${row.band}`);
        return { ...row, ...band, exact: 0 };
      })
      .toSorted((a, b) => a.lo - b.lo),
    cltv: rows
      .filter((row) => row.band === "")
      .map((row) => {
        const lo = row.top - 0.5;
        return { ...row, lo, hi: row.top, name: `Over ${String(lo)} up to ${String(row.top)}` };
      }),
  };
}
