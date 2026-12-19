import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";
import { DECIDED, loadLatestYear, type Decisions } from "../data";

/** What was applied for: a row of the chart. */
export interface Product {
  readonly key: string;
  readonly label: string;
  /** Its name in running text: "VA purchase loans". */
  readonly noun: string;
  /** What the row counts, for the table's header. */
  readonly gloss: string;
}

/**
 * The products, as the query's `product` expression names them. A home-equity line is any open-end
 * line, whatever its purpose; every other row is closed-end. USDA (rhs_or_fsa) purchase loans are
 * left out: 45k applications, too few to split eight ways.
 */
export const PRODUCTS: readonly Product[] = [
  {
    key: "purchase_va",
    label: "VA purchase",
    noun: "VA purchase loans",
    gloss: "Closed-end loans to buy a home, VA-guaranteed",
  },
  {
    key: "purchase_fha",
    label: "FHA purchase",
    noun: "FHA purchase loans",
    gloss: "Closed-end loans to buy a home, FHA-insured",
  },
  {
    key: "purchase_conventional",
    label: "Conventional purchase",
    noun: "conventional purchase loans",
    gloss: "Closed-end loans to buy a home, with no government guarantee",
  },
  {
    key: "refinancing",
    label: "Refinance",
    noun: "refinancing",
    gloss: "Closed-end refinancing that takes out no more than is owed; any loan type",
  },
  {
    key: "cash_out_refinancing",
    label: "Cash-out refinance",
    noun: "cash-out refinancing",
    gloss: "Closed-end refinancing that takes out cash; any loan type",
  },
  {
    key: "heloc",
    label: "Home-equity line",
    noun: "home-equity lines",
    gloss: "Open-end lines of credit secured by the home, for any purpose",
  },
  {
    key: "home_improvement",
    label: "Home improvement",
    noun: "home-improvement loans",
    gloss: "Closed-end loans to improve a home",
  },
  {
    key: "other_purpose",
    label: "Other purpose",
    noun: "other loans against the home",
    gloss: "Closed-end loans secured by the home for anything else: debt, cars, school",
  },
];

/** An applicant group, as the query's `grp` expression names it. */
export interface Group {
  readonly key: string;
  /** The short name a dot's label and the tooltip use. */
  readonly label: string;
  /** The legend's and the table's name. */
  readonly long: string;
}

/** A group drawn as a dot in every row. */
export interface Plotted extends Group {
  readonly fill: string;
}

/**
 * The groups drawn: Hispanic or Latino of any race, then race among the non-Hispanic. White
 * applicants, whom every gap is read against, are near-black; the three largest minority groups take
 * plotly's first three hues, which validate on white for every pair (worst ΔE 11.8 deutan, 33 for
 * normal vision). The green sits under 3:1 against white, so each dot is named in one row and in the
 * tooltip, and the table view holds every value.
 */
export const GROUPS: readonly Plotted[] = [
  { key: "White", label: "White", long: "White, not Hispanic", fill: ink.primary },
  { key: "Asian", label: "Asian", long: "Asian, not Hispanic", fill: palette.categorical[3] },
  {
    key: "Hispanic or Latino",
    label: "Hispanic",
    long: "Hispanic or Latino, any race",
    fill: palette.categorical[2],
  },
  {
    key: "Black or African American",
    label: "Black",
    long: "Black, not Hispanic",
    fill: palette.categorical[0],
  },
];

/**
 * Groups in the table view only. Joint (a mixed couple) and not-given records are a fifth of all
 * applications but no group of people; the three small groups (63k between them) are too few to plot
 * in the thin products.
 */
export const OTHER_GROUPS: readonly Group[] = [
  { key: "Joint", label: "Joint", long: "Joint (mixed couple)" },
  { key: "Race Not Available", label: "Not given", long: "Race or ethnicity not given" },
  {
    key: "American Indian or Alaska Native",
    label: "American Indian",
    long: "American Indian or Alaska Native",
  },
  {
    key: "Native Hawaiian or Other Pacific Islander",
    label: "Pacific Islander",
    long: "Native Hawaiian or Other Pacific Islander",
  },
  { key: "2 or more minority races", label: "Two or more", long: "Two or more minority races" },
];

/** A product's row: every group's count (by group key), and all applicants together. */
export interface Row {
  readonly product: Product;
  readonly all: Decisions;
  readonly groups: ReadonlyMap<string, Decisions>;
}

export interface Denials {
  readonly year: number;
  /** In PRODUCTS order; the chart sorts them. */
  readonly rows: readonly Row[];
  /** Each group across every product. */
  readonly totals: ReadonlyMap<string, Decisions>;
  readonly all: Decisions;
}

/**
 * The latest year's decided applications (originated, approved but not accepted, or denied: the CFPB's
 * denominator) and denials, by product and group. Business-purpose loans and reverse mortgages are
 * left out, and so are exempt filers' records, whose open-end flag is null so their product is
 * unknown. Reads seven low-cardinality columns of that year's loans, about 25 MiB.
 */
export async function loadDenials(): Promise<Denials> {
  const year = await loadLatestYear();
  const rows = await fetched<{ product: Utf8; grp: Utf8; denied: Float64; decided: Float64 }>(
    `select
  case when open_end_line_of_credit then 'heloc'
    when loan_purpose = 'home_purchase' then 'purchase_' || loan_type
    else loan_purpose end as product,
  case when derived_ethnicity = 'Hispanic or Latino' then 'Hispanic or Latino'
    when derived_race = 'Joint' or derived_ethnicity = 'Joint' then 'Joint'
    when derived_ethnicity = 'Not Hispanic or Latino' and derived_race <> 'Free Form Text Only'
      then derived_race
    else 'Race Not Available' end as grp,
  count(*) filter (where action_taken = 'denied')::double as denied,
  count(*)::double as decided
from lake.data.ffiec.hmda.loans
where activity_year = ${String(year)} and ${DECIDED}
  and not business_or_commercial_purpose and not reverse_mortgage
  and open_end_line_of_credit is not null
group by all`,
    { by: "activity_year", values: [year] },
  );
  const add = (a: Decisions | undefined, b: Decisions): Decisions => ({
    denied: (a?.denied ?? 0) + b.denied,
    decided: (a?.decided ?? 0) + b.decided,
  });
  const cells = new Map<string, Map<string, Decisions>>();
  for (const { product, grp, ...count } of rows)
    cells.set(product, (cells.get(product) ?? new Map<string, Decisions>()).set(grp, count));
  const out = PRODUCTS.map((product): Row => {
    const groups = cells.get(product.key) ?? new Map<string, Decisions>();
    return { product, all: [...groups.values()].reduce(add, { denied: 0, decided: 0 }), groups };
  });
  const totals = new Map<string, Decisions>();
  let all: Decisions = { denied: 0, decided: 0 };
  for (const row of out) {
    all = add(all, row.all);
    for (const [g, c] of row.groups) totals.set(g, add(totals.get(g), c));
  }
  return { year, rows: out.filter((r) => r.all.decided > 0), totals, all };
}
