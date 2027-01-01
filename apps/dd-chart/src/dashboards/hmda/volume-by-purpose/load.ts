import type { Int32 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";
import type { YearOf } from "../data";

/**
 * The stack, bottom to top: home purchase on the floor, as it barely moves, so that refinancing's
 * swing on top of it reads as its own; the small purposes as a grey cap.
 */
export const PURPOSES = [
  {
    key: "purchase",
    label: "Home purchase",
    gloss: "Loans to buy a home",
    fill: palette.categorical[0],
  },
  {
    key: "refinance",
    label: "Refinance",
    gloss: "Refinancing that takes out no more than is owed",
    fill: palette.categorical[2],
  },
  {
    key: "cashout",
    label: "Cash-out refinance",
    gloss: "Refinancing that takes out cash; where it starts is each lender's own rule",
    fill: palette.categorical[1],
  },
  {
    key: "other",
    label: "Home improvement, other",
    gloss: "Home improvement, other purposes, and the few loans with no purpose given",
    fill: ink.mixed,
  },
] as const;

type Counted = (typeof PURPOSES)[number]["key"] | "total";

/** A year of the filers table, and its originated loans by purpose once they are read. */
export type Column = YearOf<Readonly<Record<Counted, number>>>;

/**
 * One year's originated loans by purpose. Originated only: a purchased record can be the same loan
 * as another lender's origination.
 */
export async function loadOriginations(year: number) {
  const [row] = await fetched<Record<Counted, Int32>>(
    `select count(*)::int as total,
  count(*) filter (where loan_purpose = 'home_purchase')::int as purchase,
  count(*) filter (where loan_purpose = 'refinancing')::int as refinance,
  count(*) filter (where loan_purpose = 'cash_out_refinancing')::int as cashout,
  total - purchase - refinance - cashout as other
from lake.data.ffiec.hmda.loans
where activity_year = ${String(year)} and action_taken = 'originated'`,
    { by: "activity_year", values: [year] },
  );
  if (row === undefined) throw new Error(`no loans in ${String(year)}`);
  return row;
}
