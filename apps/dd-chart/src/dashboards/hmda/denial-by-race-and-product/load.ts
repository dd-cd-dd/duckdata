import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { DECIDED, loadLatestYear, type Decisions } from "../data";

/** What was applied for: a row of the chart, a column of the table. */
interface Product {
  /** As the query's `product` expression names it. */
  readonly key: string;
  readonly label: string;
  /** What it counts, for the table's header. */
  readonly gloss: string;
}

/**
 * The products plotted. A home-equity line is any open-end line, whatever its purpose; every other
 * row is closed-end. USDA (rhs_or_fsa) purchase loans are too few to split by group.
 */
const PRODUCTS: readonly Product[] = [
  {
    key: "purchase_va",
    label: "VA purchase",
    gloss: "Closed-end loans to buy a home, VA-guaranteed",
  },
  {
    key: "purchase_fha",
    label: "FHA purchase",
    gloss: "Closed-end loans to buy a home, FHA-insured",
  },
  {
    key: "purchase_conventional",
    label: "Conventional purchase",
    gloss: "Closed-end loans to buy a home, with no government guarantee",
  },
  {
    key: "refinancing",
    label: "Refinance",
    gloss: "Closed-end refinancing that takes out no more than is owed; any loan type",
  },
  {
    key: "cash_out_refinancing",
    label: "Cash-out refinance",
    gloss: "Closed-end refinancing that takes out cash; any loan type",
  },
  {
    key: "heloc",
    label: "Home-equity line",
    gloss: "Open-end lines of credit secured by the home, for any purpose",
  },
  {
    key: "home_improvement",
    label: "Home improvement",
    gloss: "Closed-end loans to improve a home",
  },
  {
    key: "other_purpose",
    label: "Other purpose",
    gloss: "Closed-end loans secured by the home for anything else: debt, cars, school",
  },
];

/** An applicant group, as the query's `grp` expression names it. */
interface Group {
  readonly key: string;
  readonly label: string;
}

/** The group every gap is read against. */
export const WHITE = "White";

/** The groups drawn, a hue each: Hispanic or Latino of any race, then race among the non-Hispanic. */
export const GROUPS: readonly (Group & { readonly colour: string })[] = [
  { key: WHITE, label: "White, not Hispanic", colour: palette.categorical[1] },
  { key: "Asian", label: "Asian, not Hispanic", colour: palette.categorical[3] },
  {
    key: "Hispanic or Latino",
    label: "Hispanic or Latino, any race",
    colour: palette.categorical[2],
  },
  {
    key: "Black or African American",
    label: "Black, not Hispanic",
    colour: palette.categorical[0],
  },
];

/**
 * The table's rows. Joint and not-given records are many but no group of people, and the other
 * three are too few to plot in the thin products.
 */
export const TABLE_GROUPS: readonly Group[] = [
  ...GROUPS,
  { key: "Joint", label: "Joint (mixed couple)" },
  { key: "Race Not Available", label: "Race or ethnicity not given" },
  { key: "American Indian or Alaska Native", label: "American Indian or Alaska Native" },
  {
    key: "Native Hawaiian or Other Pacific Islander",
    label: "Native Hawaiian or Other Pacific Islander",
  },
  { key: "2 or more minority races", label: "Two or more minority races" },
  { key: "all", label: "All applicants" },
];

/** A product and its decisions by group key, "all" among them. */
export interface Row extends Product {
  readonly groups: ReadonlyMap<string, Decisions>;
}

export interface Denials {
  readonly year: number;
  readonly products: readonly Row[];
  /** Every product together, those too small to plot included. */
  readonly total: Row;
}

/**
 * The latest year's decided applications and denials by product and group. Exempt filers' records
 * are left out: their open-end flag is null, so their product is unknown.
 */
export async function loadDenials(): Promise<Denials> {
  const year = await loadLatestYear();
  const cells = await fetched<{ product: Utf8; grp: Utf8; denied: Float64; decided: Float64 }>(
    `with decisions as (
  select action_taken,
    case when open_end_line_of_credit then 'heloc'
      when loan_purpose = 'home_purchase' then 'purchase_' || loan_type
      else loan_purpose end as product,
    case when derived_ethnicity = 'Hispanic or Latino' then 'Hispanic or Latino'
      when derived_race = 'Joint' or derived_ethnicity = 'Joint' then 'Joint'
      when derived_ethnicity = 'Not Hispanic or Latino' and derived_race <> 'Free Form Text Only'
        then derived_race
      else 'Race Not Available' end as grp
  from lake.data.ffiec.hmda.loans
  where activity_year = ${String(year)} and ${DECIDED}
    and not business_or_commercial_purpose and not reverse_mortgage
    and open_end_line_of_credit is not null
)
select coalesce(product, 'all') as product, coalesce(grp, 'all') as grp,
  count(*) filter (where action_taken = 'denied')::double as denied, count(*)::double as decided
from decisions
group by cube (decisions.product, decisions.grp)`,
    { by: "activity_year", values: [year] },
  );
  const rowOf = (product: Product): Row => ({
    ...product,
    groups: new Map(cells.filter((c) => c.product === product.key).map((c) => [c.grp, c])),
  });
  return {
    year,
    products: PRODUCTS.map(rowOf).filter((row) => row.groups.size > 0),
    total: rowOf({
      key: "all",
      label: "All products",
      gloss: "Every column, USDA purchase loans and loans with no purpose given",
    }),
  };
}
