import type { Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";
import { loadLatestYear } from "../data";

/** The public age bands, youngest first. `tick` is the axis label where columns are narrow. */
const AGES = [
  { key: "<25", label: "Under 25", tick: "<25" },
  { key: "25-34", label: "25–34", tick: "25–34" },
  { key: "35-44", label: "35–44", tick: "35–44" },
  { key: "45-54", label: "45–54", tick: "45–54" },
  { key: "55-64", label: "55–64", tick: "55–64" },
  { key: "65-74", label: "65–74", tick: "65–74" },
  { key: ">74", label: "75 and over", tick: "75+" },
] as const;

/** What a loan is for: one segment of an age band's column. */
interface Product {
  /** The query's name for it. */
  readonly key: string;
  readonly label: string;
  /** What the segment counts, for the key and the table's header. */
  readonly gloss: string;
  readonly fill: string;
}

/**
 * The stack, bottom to top: buying a home on the floor, so its fall with age reads against the
 * baseline; the three ways of drawing on a home's equity at the top, so their growth reads against
 * the 100% line. Purchase, refinance and cash-out have the hues of the dashboard's volume chart.
 */
export const PRODUCTS: readonly Product[] = [
  {
    key: "home_purchase",
    label: "Home purchase",
    gloss: "Closed-end loans to buy a home",
    fill: palette.categorical[0],
  },
  {
    key: "refinancing",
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
    key: "cash_out_refinancing",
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
    gloss:
      "Loans paid out to the owner, repaid when the home is sold; mostly for owners of 62 and over",
    fill: palette.categorical[3],
  },
];

/**
 * The latest year's originations by the first applicant's age band, each split by product in
 * PRODUCTS order. A product flag is null where the filer was exempt: unknown, not closed-end, so
 * such loans are left out, as are those whose first applicant has no age (a business or trust).
 */
export async function loadAgeProduct() {
  const year = await loadLatestYear();
  const rows = await fetched<{ age: Utf8; product: Utf8; n: Int32 }>(
    `select age_band as age,
  case
    when reverse_mortgage then 'reverse'
    when open_end_line_of_credit then 'line'
    when loan_purpose in ('home_purchase', 'refinancing', 'cash_out_refinancing') then loan_purpose
    else 'other'
  end as product,
  count(*)::int as n
-- fetched() reads both as read_parquet(), so one needs a name.
from lake.data.ffiec.hmda.loans
join lake.data.ffiec.hmda.applicants a using (activity_year, loan_id)
where activity_year = ${String(year)} and action_taken = 'originated' and applicant_role = 'applicant'
  and reverse_mortgage is not null and open_end_line_of_credit is not null
group by all`,
    { by: "activity_year", values: [year] },
  );
  const bands = AGES.map((age) => {
    const counts = PRODUCTS.map((product) => ({
      product,
      n: rows.find((r) => r.age === age.key && r.product === product.key)?.n ?? 0,
    }));
    const total = counts.reduce((sum, c) => sum + c.n, 0);
    return { ...age, total, parts: counts.map((c) => ({ ...c, share: c.n / total })) };
  });
  return { year, bands };
}
export type AgeProduct = Awaited<ReturnType<typeof loadAgeProduct>>;
