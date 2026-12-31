import { palette } from "../../../palette";
import { LENDER_KINDS, LENDER_KIND_ORDER } from "../data";

/** How each year's column is cut: by lender type, by lender size, or by what the records are. */
export type Split = "kind" | "size" | "action";

/** What a row, a block or a column counts, either of which the chart can draw as area. */
export interface Count {
  readonly records: number;
  /** 0 in the action split: one lender files many kinds of record. */
  readonly lenders: number;
}
export type Measure = keyof Count;

/** What was read for one year and one group of the splits it can be cut by. */
export interface Row extends Count, Readonly<Partial<Record<Split, string>>> {
  readonly year: number;
}

/** A block of every column: its value in the rows, and its name, contents and colour in the key. */
export interface Group {
  readonly key: string;
  readonly label: string;
  readonly gloss: string;
  readonly colour: string;
}

/** The splits and their groups, top to bottom. */
export const SPLITS: Readonly<
  Record<
    Split,
    { readonly value: Split; readonly label: string; readonly groups: readonly Group[] }
  >
> = {
  kind: {
    value: "kind",
    label: "Lender type",
    groups: LENDER_KIND_ORDER.map((key) => {
      const { plural, gloss, fill } = LENDER_KINDS[key];
      return { key, label: plural, gloss, colour: fill };
    }),
  },
  // By the records a lender filed that year: the darker, the bigger.
  size: {
    value: "size",
    label: "Lender size",
    groups: [
      {
        key: "50000_up",
        label: "50,000 or more records each",
        colour: palette.sequential.discrete(5),
      },
      {
        key: "5000_49999",
        label: "5,000 to 49,999 records each",
        colour: palette.sequential.discrete(4),
      },
      {
        key: "500_4999",
        label: "500 to 4,999 records each",
        colour: palette.sequential.discrete(3),
      },
      { key: "100_499", label: "100 to 499 records each", colour: palette.sequential.discrete(2) },
      { key: "under_100", label: "Under 100 records each", colour: palette.sequential.discrete(1) },
    ].map((band) => ({ ...band, gloss: "" })),
  },
  // Loans bought come last, as one can be the same loan as another filer's loan made. Green for a
  // loan made and red for one denied, as a reader expects; the first colours left for the rest.
  action: {
    value: "action",
    label: "What the records are",
    groups: [
      {
        key: "originated",
        label: "Loans made",
        gloss: "Applications that became loans (originated)",
        colour: palette.categorical[4],
      },
      {
        key: "approved_not_accepted",
        label: "Approved, not taken up",
        gloss: "Applications and preapproval requests approved that the applicant did not take up",
        colour: palette.categorical[1],
      },
      {
        key: "denied",
        label: "Denied",
        gloss: "Applications and preapproval requests the lender turned down",
        colour: palette.categorical[3],
      },
      {
        key: "withdrawn",
        label: "Withdrawn or incomplete",
        gloss: "Applications withdrawn by the applicant, or closed for incompleteness",
        colour: palette.categorical[0],
      },
      {
        key: "purchased",
        label: "Loans bought",
        gloss:
          "Loans the filer bought from another lender: often the same loan as another filer's origination",
        colour: palette.categorical[2],
      },
    ],
  },
};

/** One year: its total, and a block for every group of the split. */
export interface Column extends Count {
  readonly year: number;
  readonly blocks: readonly (Count & { readonly group: Group })[];
}

/** The columns of a split, in the rows' order of years. */
export function columns(rows: readonly Row[], split: Split): readonly Column[] {
  const count = (of: readonly Row[]): Count => ({
    records: of.reduce((sum, r) => sum + r.records, 0),
    lenders: of.reduce((sum, r) => sum + r.lenders, 0),
  });
  return [...new Set(rows.map((r) => r.year))].map((year) => {
    const filed = rows.filter((r) => r.year === year);
    const blocks = SPLITS[split].groups.map((group) => ({
      group,
      ...count(filed.filter((r) => r[split] === group.key)),
    }));
    return { year, ...count(filed), blocks };
  });
}
