import type { LenderKind } from "../data";

// The contract of the products chart, shared by its loader, its section and its chart: the latest
// year's originations as a cube of lender type by six product dimensions, the values of each in the
// order they are stacked, and the cuts a reader can choose. The chart is parallel sets: a column of
// lender types, then two product columns, every column the same total, the ribbons between them
// split and coloured by lender type, so width is loans everywhere on it.

export type Lien = "first_lien" | "subordinate_lien";
/** From open_end_line_of_credit, reverse_mortgage, intro_rate_period_status and loan_term_months. */
export type Structure =
  | "fixed_30"
  | "fixed_15"
  | "fixed_other"
  | "adjustable"
  | "line"
  | "reverse"
  | "unknown";
export type LoanType = "conventional" | "fha" | "va" | "rhs_or_fsa";
/** loans.loan_purpose, with the few 'not_applicable' folded into other_purpose. */
export type Purpose =
  | "home_purchase"
  | "refinancing"
  | "cash_out_refinancing"
  | "home_improvement"
  | "other_purpose";
/** loans.purchaser_type grouped: sales within the calendar year only. */
export type Buyer =
  | "fannie_freddie"
  | "ginnie_mae"
  | "private_securitizer"
  | "lender"
  | "other"
  | "not_sold";
/** loans.business_or_commercial_purpose; null (the lender was exempt) is unknown, never personal. */
export type Business = "personal" | "business" | "unknown";

/** One combination of lender type and product, with the loans originated in it. */
export interface Cell {
  readonly kind: LenderKind;
  readonly lien: Lien;
  readonly structure: Structure;
  readonly type: LoanType;
  readonly purpose: Purpose;
  readonly buyer: Buyer;
  readonly business: Business;
  readonly loans: number;
}

/** A product dimension: a key of Cell other than the lender and the count. */
export type Dim = "lien" | "structure" | "type" | "purpose" | "buyer" | "business";

/** One value of a dimension. */
export interface Value<K extends string = string> {
  readonly key: K;
  readonly label: string;
  /** What it counts, for the tooltip and the table's title attribute. */
  readonly gloss: string;
  /** The filer left it out, as its partial exemption allows: drawn apart (hatched), never as a product. */
  readonly unknown: boolean;
}

/** Every dimension's values, top to bottom: the order its column stacks them in. */
export const DIMS: {
  readonly [D in Dim]: { readonly label: string; readonly values: readonly Value<Cell[D]>[] };
} = {
  lien: {
    label: "Lien",
    values: [
      {
        key: "first_lien",
        label: "First lien",
        gloss: "Secured by the first claim on the home",
        unknown: false,
      },
      {
        key: "subordinate_lien",
        label: "Second lien",
        gloss:
          "A junior claim behind another mortgage: home-equity loans and lines, piggyback loans",
        unknown: false,
      },
    ],
  },
  structure: {
    label: "Structure",
    values: [
      {
        key: "fixed_30",
        label: "30-year fixed",
        gloss: "Closed-end, fixed rate, a 360-month term",
        unknown: false,
      },
      {
        key: "fixed_15",
        label: "15-year fixed",
        gloss: "Closed-end, fixed rate, a 180-month term",
        unknown: false,
      },
      {
        key: "fixed_other",
        label: "Fixed, other term",
        gloss:
          "Closed-end and fixed rate with any other term: mostly 20 years, 10 years or shorter, and balloons; and the few filed with no term",
        unknown: false,
      },
      {
        key: "adjustable",
        label: "Adjustable rate",
        gloss:
          "Closed-end with an introductory rate period, including the few variable from the first month",
        unknown: false,
      },
      {
        key: "line",
        label: "Line of credit",
        gloss: "Open-end lines of credit: home-equity lines (HELOCs), mostly",
        unknown: false,
      },
      {
        key: "reverse",
        label: "Reverse mortgage",
        gloss: "Reverse mortgages, closed-end or open-end",
        unknown: false,
      },
      {
        key: "unknown",
        label: "Not reported",
        gloss:
          "The lender left out whether the loan is a line, a reverse mortgage, or its rate and term, as the partial exemption lets smaller banks and credit unions do",
        unknown: true,
      },
    ],
  },
  type: {
    label: "Government backing",
    values: [
      {
        key: "conventional",
        label: "Conventional",
        gloss: "Not insured or guaranteed by a government agency",
        unknown: false,
      },
      {
        key: "fha",
        label: "FHA",
        gloss: "Insured by the Federal Housing Administration",
        unknown: false,
      },
      {
        key: "va",
        label: "VA",
        gloss: "Guaranteed by the Department of Veterans Affairs",
        unknown: false,
      },
      {
        key: "rhs_or_fsa",
        label: "USDA",
        gloss: "Guaranteed by the Rural Housing Service or the Farm Service Agency",
        unknown: false,
      },
    ],
  },
  purpose: {
    label: "Purpose",
    values: [
      {
        key: "home_purchase",
        label: "Home purchase",
        gloss: "To buy a home",
        unknown: false,
      },
      {
        key: "refinancing",
        label: "Refinance",
        gloss: "Refinancing that takes out no more than is owed",
        unknown: false,
      },
      {
        key: "cash_out_refinancing",
        label: "Cash-out refinance",
        gloss: "Refinancing that takes out cash; where it starts is each lender's own rule",
        unknown: false,
      },
      {
        key: "home_improvement",
        label: "Home improvement",
        gloss: "To improve a home",
        unknown: false,
      },
      {
        key: "other_purpose",
        label: "Other purpose",
        gloss: "Any other purpose, and the few loans filed with none",
        unknown: false,
      },
    ],
  },
  buyer: {
    label: "Who bought it",
    values: [
      {
        key: "fannie_freddie",
        label: "Fannie Mae or Freddie Mac",
        gloss: "Sold within the year to Fannie Mae or Freddie Mac",
        unknown: false,
      },
      {
        key: "ginnie_mae",
        label: "Ginnie Mae",
        gloss: "Pooled within the year into Ginnie Mae securities: FHA, VA and USDA loans",
        unknown: false,
      },
      {
        key: "private_securitizer",
        label: "Private securitiser",
        gloss: "Sold within the year to a private securitiser",
        unknown: false,
      },
      {
        key: "lender",
        label: "Another lender",
        gloss:
          "Sold within the year to a bank, credit union, mortgage or finance company: often an aggregator that files it again as a loan bought",
        unknown: false,
      },
      {
        key: "other",
        label: "Affiliate, insurer, other",
        gloss: "Sold within the year to an affiliate, a life insurer, Farmer Mac or another buyer",
        unknown: false,
      },
      {
        key: "not_sold",
        label: "Not sold in the year",
        gloss:
          "Kept, or sold only after the year ended: a loan made in December and sold in January counts here",
        unknown: false,
      },
    ],
  },
  business: {
    label: "Business use",
    values: [
      {
        key: "personal",
        label: "Personal",
        gloss: "Not primarily for a business or commercial purpose",
        unknown: false,
      },
      {
        key: "business",
        label: "Business or investment",
        gloss:
          "Primarily for a business or commercial purpose: mostly loans on investment property",
        unknown: false,
      },
      {
        key: "unknown",
        label: "Not reported",
        gloss:
          "The lender left it out, as the partial exemption lets smaller banks and credit unions do",
        unknown: true,
      },
    ],
  },
};

/** A cut the reader can choose: the two product columns after the lender types. */
export interface Preset {
  readonly key:
    | "lien-structure"
    | "structure-buyer"
    | "type-buyer"
    | "purpose-lien"
    | "structure-business";
  /** The radio's label. */
  readonly label: string;
  readonly dims: readonly [Dim, Dim];
}

/** The cuts, the first the default. */
export const PRESETS: readonly [Preset, ...Preset[]] = [
  { key: "lien-structure", label: "Lien, then structure", dims: ["lien", "structure"] },
  { key: "structure-buyer", label: "Structure, then buyer", dims: ["structure", "buyer"] },
  { key: "type-buyer", label: "Backing, then buyer", dims: ["type", "buyer"] },
  { key: "purpose-lien", label: "Purpose, then lien", dims: ["purpose", "lien"] },
  {
    key: "structure-business",
    label: "Structure, then business use",
    dims: ["structure", "business"],
  },
];

/** The latest year's originated loans. */
export interface Products {
  readonly year: number;
  /** Every combination with at least one loan. */
  readonly cells: readonly Cell[];
  /** The sum of every cell's loans. */
  readonly loans: number;
}
