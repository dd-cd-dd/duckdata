import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { loadLatestYear } from "../data";

/**
 * One stretch of a ratio, in percent, from `lo` to `hi`, and the applications whose ratio fell in
 * it. Density is `applications / (hi - lo)`, so bands of unequal width compare fairly.
 */
export interface Bin {
  readonly lo: number;
  readonly hi: number;
  /** How the tooltip and the table name it: "49% (49.0 to 49.9)". */
  readonly name: string;
  readonly applications: number;
  /** Of `applications`, the denied: underwriting.denial_reasons_status = 'reported'. */
  readonly denied: number;
  /** Of `applications`, those filed at exactly `hi` (the CLTV panel; 0 on the DTI panel). */
  readonly exact: number;
}

/** A band with no upper edge, so no width and no density: DTI over 60%. */
export interface Open {
  readonly name: string;
  readonly applications: number;
  readonly denied: number;
}

/** One panel's data: its bins in order, an open band past the last, and every application counted. */
export interface Distribution {
  readonly bins: readonly Bin[];
  readonly open: Open | undefined;
  readonly total: number;
}

/** A line a loan program draws, and what draws it. */
export interface Limit {
  readonly at: number;
  readonly label: string;
  readonly gloss: string;
}

/**
 * DTI's limits sit on band edges: the public file truncates 36 to 49 to whole points, so the bar
 * at 42 is 42.0 to 42.9, just under the line at 43.
 */
export const DTI_LIMITS: readonly Limit[] = [
  {
    at: 43,
    label: "43",
    gloss: "FHA's standard limit, and the Qualified Mortgage cap until 2021",
  },
  { at: 45, label: "45", gloss: "Fannie Mae's and Freddie Mac's limit without their software" },
  { at: 50, label: "50", gloss: "Fannie Mae's and Freddie Mac's ceiling with their software" },
];

/** The CLTVs loan programs are built to: each is the most a program lends against the home. */
export const CLTV_LIMITS: readonly Limit[] = [
  { at: 80, label: "80", gloss: "Above 80, a conventional loan needs mortgage insurance" },
  { at: 85, label: "85", gloss: "A step in mortgage-insurance pricing" },
  { at: 90, label: "90", gloss: "A step in mortgage-insurance pricing" },
  {
    at: 95,
    label: "95",
    gloss:
      "A step in mortgage-insurance pricing, and the most Fannie Mae and Freddie Mac lend on many loans",
  },
  { at: 96.5, label: "96.5", gloss: "FHA's maximum: 3.5% down" },
  { at: 97, label: "97", gloss: "Fannie Mae's and Freddie Mac's low-down-payment maximum" },
  { at: 100, label: "100", gloss: "VA and USDA loans: nothing down" },
];

/** The public file's DTI bands with a width, in order, as [band, lo, hi, name]. */
const DTI_BANDS: readonly (readonly [string, number, number, string])[] = [
  ["<20%", 0, 20, "Under 20%"],
  ["20%-<30%", 20, 30, "20% to under 30%"],
  ["30%-<36%", 30, 36, "30% to under 36%"],
  ...Array.from({ length: 14 }, (_, i): readonly [string, number, number, string] => [
    String(36 + i),
    36 + i,
    37 + i,
    `${String(36 + i)}% (${String(36 + i)}.0 to ${String(36 + i)}.9)`,
  ]),
  // 50%-60% includes 60, so it is 11 points wide: 50.0 to 60.9.
  ["50%-60%", 50, 61, "50% to 60%"],
];

/** Both panels' data, for the latest year. */
export interface Underwriting {
  readonly year: number;
  readonly dti: Distribution;
  readonly cltv: Distribution;
}

/**
 * The latest year's applications by DTI band and by combined loan-to-value in half points, with
 * the denied among them, in one pass over three columns of `underwriting` (about 40 MiB).
 *
 * A record with a real DTI band is a decided application (withdrawn, incomplete and purchased
 * records are not_applicable, exempt filers' are exempt); a denied one is the record with denial
 * reasons. CLTV bins are closed on their top: the 80 bin is over 79.5 up to and including 80, so a
 * loan built to land on a line counts with the line and the first bin past it holds those just
 * over. Filed ratios run to 100 billion, so only 1.5 to 150 count, the FIG's own warning range.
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
    `with u as (
  select debt_to_income_band as band, combined_loan_to_value_ratio as cltv,
    ceil(combined_loan_to_value_ratio * 2) / 2 as top, denial_reasons_status = 'reported' as denied
  from lake.data.ffiec.hmda.underwriting
  where activity_year = ${String(year)}
)
select coalesce(band, '') as band, coalesce(top, 0)::double as top, count(*)::double as applications,
  count(*) filter (where denied)::double as denied, count(*) filter (where cltv = top)::double as exact
from u
group by grouping sets ((band), (top))
having (grouping(band) = 0 and band not in ('not_applicable', 'exempt'))
  or (grouping(top) = 0 and top between 1.5 and 150)
order by top`,
    { by: "activity_year", values: [year] },
  );
  const [dtiRows, cltvRows] = [
    rows.filter((r) => r.band !== ""),
    rows.filter((r) => r.band === ""),
  ];
  const known = new Set([...DTI_BANDS.map(([band]) => band), ">60%"]);
  const stray = dtiRows.find((row) => !known.has(row.band));
  if (stray !== undefined) throw new Error(`unknown DTI band ${stray.band}`);
  const of = (band: string) => dtiRows.find((row) => row.band === band);
  const over = of(">60%");
  const total = (list: readonly { applications: number }[]) =>
    list.reduce((sum, row) => sum + row.applications, 0);
  return {
    year,
    dti: {
      bins: DTI_BANDS.map(([band, lo, hi, name]): Bin => {
        const row = of(band);
        return {
          lo,
          hi,
          name,
          applications: row?.applications ?? 0,
          denied: row?.denied ?? 0,
          exact: 0,
        };
      }),
      open: over && { name: "Over 60%", applications: over.applications, denied: over.denied },
      total: total(dtiRows),
    },
    cltv: {
      bins: cltvRows.map((row) => ({
        lo: row.top - 0.5,
        hi: row.top,
        name: `Over ${formatRatio(row.top - 0.5)} up to ${formatRatio(row.top)}`,
        applications: row.applications,
        denied: row.denied,
        exact: row.exact,
      })),
      open: undefined,
      total: total(cltvRows),
    },
  };
}

/** A ratio in percent, to the half point it is binned at: "80", "96.5". */
export const formatRatio = (x: number): string => (Number.isInteger(x) ? String(x) : x.toFixed(1));
