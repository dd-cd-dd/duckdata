import type { Float64, Struct, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { loadLatestYear } from "../data";

/** The loan types, by federal backing. Some colours are light, so every line is named at its end. */
const KINDS = [
  { key: "fha", label: "FHA", stroke: palette.categorical[1] },
  { key: "rhs_or_fsa", label: "USDA", stroke: palette.categorical[3] },
  { key: "va", label: "VA", stroke: palette.categorical[2] },
  { key: "conventional", label: "Conventional", stroke: palette.categorical[0] },
] as const;

/** Bands of loan amount per tenfold: twelve, so each is about 21% wider than the last. */
const PER_DECADE = 12;
/** A band is drawn for a type only with at least this many loans in it. */
const MIN_LOANS = 1000;
/** Loans under this are left out: the amount is a $10,000 band, too coarse for a share below it. */
const FLOOR = 50_000;

/** The 25th, 50th and 75th percentiles. */
type Quartiles = Struct<{ low: Float64; mid: Float64; high: Float64 }>;

/** One loan-amount band of one type (or of all loans). */
export interface Band {
  readonly bin: number;
  /** The band's loan amounts, from its lowest $10k band's floor to its highest's ceiling. */
  readonly from: number;
  readonly to: number;
  /** Median loan amount: where the band is drawn. */
  readonly amount: number;
  readonly loans: number;
  readonly dollars: Quartiles["TValue"];
  /** Total loan costs as a fraction of the loan. */
  readonly percent: Quartiles["TValue"];
}

export interface Costs {
  readonly year: number;
  /** Each loan type and its bands, smallest loans first. */
  readonly lines: readonly ((typeof KINDS)[number] & { readonly bands: readonly Band[] })[];
  /** The bands over all loan types, for the table and the crosshair. */
  readonly all: readonly Band[];
}

/**
 * The latest year's first-lien originations with a Closing Disclosure total. A total of the loan
 * amount or more is a filing error (one 2025 total is $110 billion) and is left out.
 */
export async function loadCosts(): Promise<Costs> {
  const year = await loadLatestYear();
  const rows = await fetched<{
    type: Utf8;
    bin: Float64;
    from: Float64;
    to: Float64;
    amount: Float64;
    loans: Float64;
    dollars: Quartiles;
    percent: Quartiles;
  }>(
    `with d as (
  select loan_type as type, loan_amount_midpoint::double as amount, total_loan_costs as cost,
    cost / amount as share, floor(log10(amount) * ${String(PER_DECADE)}) as bin
  -- fetched() reads both as read_parquet(), so one needs a name.
  from lake.data.ffiec.hmda.loans
  join lake.data.ffiec.hmda.origination_fees f using (activity_year, loan_id)
  where activity_year = ${String(year)} and action_taken = 'originated' and lien_status = 'first_lien'
    and amount >= ${String(FLOOR)} and cost < amount
)
select coalesce(type, 'all') as type, bin, min(amount) - 5000 as "from", max(amount) + 5000 as "to",
  median(amount) as amount, count(*)::double as loans,
  {low: quantile_cont(cost, 0.25), mid: median(cost), high: quantile_cont(cost, 0.75)} as dollars,
  {low: quantile_cont(share, 0.25), mid: median(share), high: quantile_cont(share, 0.75)} as percent
from d
group by grouping sets ((d.type, bin), (bin))
having loans >= ${String(MIN_LOANS)}
order by bin`,
    { by: "activity_year", values: [year] },
  );
  const of = (type: string) => rows.filter((r) => r.type === type);
  return { year, lines: KINDS.map((k) => ({ ...k, bands: of(k.key) })), all: of("all") };
}
