import { LENDER_KIND_ORDER, LENDER_KINDS, type LenderKind } from "../data";

// The latest year's originations as a cube of lender type by six features of the loan, each
// feature's values in the order they are stacked, and the cuts a reader can choose.

export type Dim = "kind" | "lien" | "structure" | "type" | "purpose" | "buyer" | "business";

/** One combination of lender type and product, with the loans originated in it. */
export type Cell = Readonly<Record<Dim, string>> & {
  readonly kind: LenderKind;
  readonly loans: number;
};

export interface Products {
  readonly year: number;
  readonly cells: readonly Cell[];
}

interface Value {
  readonly label: string;
  /** What it counts, for the tooltip and the table's title attribute. */
  readonly gloss: string;
}

/**
 * Every value of each dimension, top to bottom. `unknown` is what the filer left out, as its partial
 * exemption allows: drawn hatched, never as a product.
 */
export const DIMS: Readonly<
  Record<Dim, { readonly label: string; readonly values: Readonly<Record<string, Value>> }>
> = {
  kind: {
    label: "Lender type",
    values: Object.fromEntries(
      LENDER_KIND_ORDER.map((kind) => {
        const { plural, gloss } = LENDER_KINDS[kind];
        return [kind, { label: plural, gloss }];
      }),
    ),
  },
  lien: {
    label: "Lien",
    values: {
      first_lien: { label: "First lien", gloss: "Secured by the first claim on the home" },
      subordinate_lien: {
        label: "Second lien",
        gloss:
          "A junior claim behind another mortgage: home-equity loans and lines, piggyback loans",
      },
    },
  },
  structure: {
    label: "Structure",
    values: {
      fixed_30: { label: "30-year fixed", gloss: "Closed-end, fixed rate, a 360-month term" },
      fixed_15: { label: "15-year fixed", gloss: "Closed-end, fixed rate, a 180-month term" },
      fixed_other: {
        label: "Fixed, other term",
        gloss:
          "Closed-end and fixed rate with any other term: mostly 20 years, 10 years or shorter, and balloons; and the few filed with no term",
      },
      adjustable: {
        label: "Adjustable rate",
        gloss:
          "Closed-end with an introductory rate period, including the few variable from the first month",
      },
      line: {
        label: "Line of credit",
        gloss: "Open-end lines of credit: home-equity lines (HELOCs), mostly",
      },
      reverse: { label: "Reverse mortgage", gloss: "Reverse mortgages, closed-end or open-end" },
      unknown: {
        label: "Not reported",
        gloss:
          "The lender left out whether the loan is a line, a reverse mortgage, or its rate and term, as the partial exemption lets smaller banks and credit unions do",
      },
    },
  },
  type: {
    label: "Backing",
    values: {
      conventional: {
        label: "Conventional",
        gloss: "Not insured or guaranteed by a government agency",
      },
      fha: { label: "FHA", gloss: "Insured by the Federal Housing Administration" },
      va: { label: "VA", gloss: "Guaranteed by the Department of Veterans Affairs" },
      rhs_or_fsa: {
        label: "USDA",
        gloss: "Guaranteed by the Rural Housing Service or the Farm Service Agency",
      },
    },
  },
  purpose: {
    label: "Purpose",
    values: {
      home_purchase: { label: "Home purchase", gloss: "To buy a home" },
      refinancing: { label: "Refinance", gloss: "Refinancing that takes out no more than is owed" },
      cash_out_refinancing: {
        label: "Cash-out refinance",
        gloss: "Refinancing that takes out cash; where it starts is each lender's own rule",
      },
      home_improvement: { label: "Home improvement", gloss: "To improve a home" },
      other_purpose: {
        label: "Other purpose",
        gloss: "Any other purpose, and the few loans filed with none",
      },
    },
  },
  buyer: {
    label: "Who bought it",
    values: {
      fannie_freddie: {
        label: "Fannie Mae or Freddie Mac",
        gloss: "Sold within the year to Fannie Mae or Freddie Mac",
      },
      ginnie_mae: {
        label: "Ginnie Mae",
        gloss: "Pooled within the year into Ginnie Mae securities: FHA, VA and USDA loans",
      },
      private_securitizer: {
        label: "Private securitiser",
        gloss: "Sold within the year to a private securitiser",
      },
      lender: {
        label: "Another lender",
        gloss:
          "Sold within the year to a bank, credit union, mortgage or finance company: often an aggregator that files it again as a loan bought",
      },
      other: {
        label: "Affiliate, insurer, other",
        gloss: "Sold within the year to an affiliate, a life insurer, Farmer Mac or another buyer",
      },
      not_sold_in_year: {
        label: "Not sold in the year",
        gloss:
          "Kept, or sold only after the year ended: a loan made in December and sold in January counts here",
      },
    },
  },
  business: {
    label: "Business use",
    values: {
      personal: { label: "Personal", gloss: "Not primarily for a business or commercial purpose" },
      business: {
        label: "Business or investment",
        gloss:
          "Primarily for a business or commercial purpose: mostly loans on investment property",
      },
      unknown: {
        label: "Not reported",
        gloss:
          "The lender left it out, as the partial exemption lets smaller banks and credit unions do",
      },
    },
  },
};

/** The two product columns a reader can choose, the first the default. */
export interface Cut {
  readonly label: string;
  readonly dims: readonly [Dim, Dim];
}
export const CUTS: readonly [Cut, ...Cut[]] = [
  { label: "Lien, then structure", dims: ["lien", "structure"] },
  { label: "Structure, then buyer", dims: ["structure", "buyer"] },
  { label: "Backing, then buyer", dims: ["type", "buyer"] },
  { label: "Purpose, then lien", dims: ["purpose", "lien"] },
  { label: "Structure, then business use", dims: ["structure", "business"] },
];

/** The loans in `cells`, in all and by lender type. */
export function count(cells: readonly Cell[]) {
  const byKind: Record<LenderKind, number> = { nonbank: 0, bank: 0, credit_union: 0 };
  for (const { kind, loans } of cells) byKind[kind] += loans;
  return { byKind, loans: byKind.nonbank + byKind.bank + byKind.credit_union };
}
