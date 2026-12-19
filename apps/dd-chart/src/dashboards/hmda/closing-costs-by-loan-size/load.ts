import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { loadLatestYear } from "../data";

/** The three loan types drawn, by the federal backing of the loan; USDA loans are too few for a line. */
export type LoanType = "conventional" | "fha" | "va";

export interface Kind {
  readonly key: LoanType;
  readonly label: string;
  readonly gloss: string;
  readonly stroke: string;
}

/**
 * Validated on white (all pairs): normal-vision ΔE ≥ 33, CVD ≥ 11.8 (green to red, deutan). The
 * green is under 3:1 against white, so every line is also named at its end and in the table.
 */
export const KINDS: readonly Kind[] = [
  {
    key: "fha",
    label: "FHA",
    gloss:
      "Insured by the Federal Housing Administration; the upfront insurance premium, 1.75% of the loan, is a closing cost",
    stroke: palette.categorical[2],
  },
  {
    key: "va",
    label: "VA",
    gloss:
      "Guaranteed by Veterans Affairs; its funding fee is a closing cost, waived for disabled veterans",
    stroke: palette.categorical[3],
  },
  {
    key: "conventional",
    label: "Conventional",
    gloss: "No government backing",
    stroke: palette.categorical[0],
  },
];

/** Bands of loan amount per tenfold: twelve, so each is about 21% wider than the last. */
const PER_DECADE = 12;
/** A band is drawn for a type only with at least this many loans in it. */
export const MIN_LOANS = 1000;
/** Loans under this are left out: the amount is a $10,000 band, too coarse for a share below it. */
export const FLOOR = 50_000;

/** The 25th, 50th and 75th percentiles. */
export interface Quartiles {
  readonly low: number;
  readonly mid: number;
  readonly high: number;
}

/** One loan-amount band of one type (or of all loans). */
export interface Band {
  readonly bin: number;
  /** The band's loan amounts, from its lowest $10k band's floor to its highest's ceiling. */
  readonly from: number;
  readonly to: number;
  /** Median loan amount: where the band is drawn. */
  readonly amount: number;
  readonly loans: number;
  readonly dollars: Quartiles;
  /** Total loan costs as a fraction of the loan. */
  readonly percent: Quartiles;
}

export interface Costs {
  readonly year: number;
  /** Bands of each drawn type with at least MIN_LOANS loans, smallest loans first. */
  readonly lines: ReadonlyMap<LoanType, readonly Band[]>;
  /** Every band over all loan types (USDA included), for the takeaway and the crosshair. */
  readonly all: readonly Band[];
  /** First-lien originations with a Closing Disclosure total, all counted below. */
  readonly loans: number;
  readonly small: number;
  /** Costs filed as the loan amount or more: errors as filed. */
  readonly oversized: number;
  readonly usda: number;
}

/**
 * The latest year's first-lien originations with a Closing Disclosure total: loans joined to
 * origination_fees on (activity_year, loan_id), the year on both sides, as only that year's files
 * of each table are read (≈ 130 MiB, the two loan_id columns most of it). Quartiles per band of loan amount, per type and
 * over all types in one pass. A total of the loan amount or more is a filing error (one 2025 total
 * is $110 billion), and loans under FLOOR are too coarse; both are only counted.
 */
export async function loadCosts(): Promise<Costs> {
  const year = await loadLatestYear();
  const y = String(year);
  const rows = await fetched<{
    type: Utf8;
    bin: Int32;
    loans: Float64;
    amount: Float64;
    lo: Float64;
    hi: Float64;
    d25: Float64;
    d50: Float64;
    d75: Float64;
    p25: Float64;
    p50: Float64;
    p75: Float64;
  }>(
    `with d as (
  select l.loan_type as type, l.loan_amount_midpoint::double as amount, f.total_loan_costs as cost,
    case when l.loan_amount_midpoint < ${String(FLOOR)} then -1 when f.total_loan_costs >= l.loan_amount_midpoint then -2
      else floor(log10(l.loan_amount_midpoint) * ${String(PER_DECADE)})::int end as bin
  from lake.data.ffiec.hmda.loans l
  join lake.data.ffiec.hmda.origination_fees f on f.activity_year = l.activity_year and f.loan_id = l.loan_id
  where l.activity_year = ${y} and f.activity_year = ${y}
    and l.action_taken = 'originated' and l.lien_status = 'first_lien'
    and f.total_loan_costs is not null and l.loan_amount_midpoint is not null and l.loan_type is not null
)
select if(grouping(type) = 1, 'all', type) as type, bin, count(*)::double as loans,
  median(amount) as amount, min(amount) - 5000 as lo, max(amount) + 5000 as hi,
  quantile_cont(cost, 0.25) as d25, quantile_cont(cost, 0.5) as d50, quantile_cont(cost, 0.75) as d75,
  quantile_cont(cost / amount, 0.25) as p25, quantile_cont(cost / amount, 0.5) as p50,
  quantile_cont(cost / amount, 0.75) as p75
from d group by grouping sets ((type, bin), (bin))`,
    { by: "activity_year", values: [year] },
  );
  const lines = new Map<LoanType, Band[]>(KINDS.map((k) => [k.key, []]));
  const all: Band[] = [];
  let loans = 0;
  let small = 0;
  let oversized = 0;
  let usda = 0;
  for (const r of rows) {
    const n = r.loans;
    if (r.type === "all") {
      loans += n;
      if (r.bin === -1) small += n;
      if (r.bin === -2) oversized += n;
    } else if (r.type === "rhs_or_fsa" && r.bin >= 0) usda += n;
    if (r.bin < 0) continue;
    const band: Band = {
      bin: r.bin,
      from: r.lo,
      to: r.hi,
      amount: r.amount,
      loans: n,
      dollars: { low: r.d25, mid: r.d50, high: r.d75 },
      percent: { low: r.p25, mid: r.p50, high: r.p75 },
    };
    const kind = KINDS.find((k) => k.key === r.type);
    if (r.type === "all") all.push(band);
    else if (kind !== undefined && n >= MIN_LOANS) lines.get(kind.key)?.push(band);
  }
  const order = (a: Band, b: Band) => a.bin - b.bin;
  return {
    year,
    lines: new Map([...lines].map(([k, bands]) => [k, bands.toSorted(order)])),
    all: all.toSorted(order),
    loans,
    small,
    oversized,
    usda,
  };
}

/** The band whose median loan amount is nearest `amount` on the log scale. */
export const nearest = (bands: readonly Band[], amount: number): Band | undefined =>
  bands.toSorted(
    (a, b) => Math.abs(Math.log(a.amount / amount)) - Math.abs(Math.log(b.amount / amount)),
  )[0];
