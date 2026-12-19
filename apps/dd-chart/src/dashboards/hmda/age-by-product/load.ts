import type { Int64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";
import { loadLatestYear } from "../data";

/** The public age bands of the first applicant, youngest first (sort by this list, never as text). */
export const AGES = ["<25", "25-34", "35-44", "45-54", "55-64", "65-74", ">74"] as const;
export type Age = (typeof AGES)[number];

/** How a band reads on the axis and in the tooltip. */
export const AGE_LABEL: Readonly<Record<Age, string>> = {
  "<25": "Under 25",
  "25-34": "25–34",
  "35-44": "35–44",
  "45-54": "45–54",
  "55-64": "55–64",
  "65-74": "65–74",
  ">74": "75 and over",
};

/** The axis label where columns are narrow. */
export const AGE_TICK: Readonly<Record<Age, string>> = {
  "<25": "<25",
  "25-34": "25–34",
  "35-44": "35–44",
  "45-54": "45–54",
  "55-64": "55–64",
  "65-74": "65–74",
  ">74": "75+",
};

export type ProductKey = "purchase" | "refinance" | "other" | "cashout" | "line" | "reverse";

/** What a loan is for: one segment of an age band's column. */
export interface Product {
  readonly key: ProductKey;
  readonly label: string;
  /** What the segment counts, for the key and the table's header. */
  readonly gloss: string;
  readonly fill: string;
}

/**
 * The stack, bottom to top: buying a home on the floor, so its fall from the youngest band to the
 * oldest reads against the baseline; the three ways of drawing on a home's equity hang from the
 * top, so their growth reads against the 100% line; plain refinancing and the small purposes in
 * between. Purchase, refinance and cash-out keep the hues the dashboard's volume chart gives them.
 * Validated on white: every adjacent pair clears ΔE 15 for normal vision and 8 under CVD (worst:
 * grey to red, 11.7 protan); orange and green are under 3:1 against white, so every segment is
 * named in the key and the table.
 */
export const PRODUCTS: readonly Product[] = [
  {
    key: "purchase",
    label: "Home purchase",
    gloss: "Closed-end loans to buy a home",
    fill: palette.categorical[0],
  },
  {
    key: "refinance",
    label: "Refinance",
    gloss: "Closed-end refinancing that takes out no more than is owed",
    fill: palette.categorical[2],
  },
  {
    key: "other",
    label: "Home improvement, other",
    gloss: "Closed-end loans for home improvement or any other purpose, mostly second-lien loans",
    fill: ink.mixed,
  },
  {
    key: "cashout",
    label: "Cash-out refinance",
    gloss: "Closed-end refinancing that takes out cash; where it starts is each lender's own rule",
    fill: palette.categorical[1],
  },
  {
    key: "line",
    label: "Home-equity line",
    gloss: "Open-end lines of credit secured by the home, whatever they are drawn for",
    fill: palette.categorical[4],
  },
  {
    key: "reverse",
    label: "Reverse mortgage",
    gloss: "Loans paid out to the owner, repaid when the home is sold; for owners of 62 and over",
    fill: palette.categorical[3],
  },
];

/** The products that borrow against a home already owned: the top of each column. */
export const EQUITY: readonly ProductKey[] = ["cashout", "line", "reverse"];

/** One age band's originations by product, in PRODUCTS order. */
export interface Band {
  readonly age: Age;
  readonly counts: readonly number[];
  readonly total: number;
}

/** A year's originations by the first applicant's age band and product. */
export interface AgeProduct {
  readonly year: number;
  readonly bands: readonly Band[];
  /** Originations whose first applicant has no age (a business or trust; purchased-in loans). */
  readonly noAge: number;
  /** Originations with an age band whose lender was exempt from reporting the product flags. */
  readonly unknownProduct: number;
}

/**
 * The latest year's originations by the first applicant's age band and product: a join of loans to
 * applicants on (activity_year, loan_id), with the year on both sides, as only that year's files
 * of each table are read. Both loan_id columns are most of its ≈ 120 MiB. A product flag is
 * null where the filer was exempt: unknown, not closed-end, so such loans are counted apart.
 */
export async function loadAgeProduct(): Promise<AgeProduct> {
  const year = await loadLatestYear();
  const y = String(year);
  const rows = await fetched<{ age: Utf8; product: Utf8; n: Int64 }>(
    `select a.age_band as age,
  case
    when l.reverse_mortgage then 'reverse'
    when l.reverse_mortgage is null or l.open_end_line_of_credit is null then 'unknown'
    when l.open_end_line_of_credit then 'line'
    when l.loan_purpose = 'home_purchase' then 'purchase'
    when l.loan_purpose = 'refinancing' then 'refinance'
    when l.loan_purpose = 'cash_out_refinancing' then 'cashout'
    else 'other'
  end as product,
  count(*) as n
from lake.data.ffiec.hmda.loans l
join lake.data.ffiec.hmda.applicants a on a.activity_year = l.activity_year and a.loan_id = l.loan_id
where l.activity_year = ${y} and a.activity_year = ${y}
  and l.action_taken = 'originated' and a.applicant_role = 'applicant'
group by all`,
    { by: "activity_year", values: [year] },
  );
  const counts = new Map<Age, number[]>(AGES.map((age) => [age, PRODUCTS.map(() => 0)]));
  let noAge = 0;
  let unknownProduct = 0;
  for (const row of rows) {
    const n = Number(row.n);
    const band = AGES.find((age) => age === row.age);
    if (band === undefined) noAge += n;
    else if (row.product === "unknown") unknownProduct += n;
    else {
      const p = PRODUCTS.findIndex((product) => product.key === row.product);
      const list = counts.get(band);
      if (p < 0 || list === undefined) throw new Error(`unexpected product ${row.product}`);
      list[p] = (list[p] ?? 0) + n;
    }
  }
  const bands = AGES.map((age) => {
    const list = counts.get(age) ?? [];
    return { age, counts: list, total: list.reduce((a, b) => a + b, 0) };
  });
  return { year, bands, noAge, unknownProduct };
}
