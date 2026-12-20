import { labelInk, palette, type CssColor } from "../../../palette";
import { LENDER_KINDS, LENDER_KIND_ORDER, type LenderKind } from "../data";

// The contract of the filings chart, shared by its loader, its section and its chart: what is read,
// the splits a reader can choose, and the columns every view of it draws. The chart is a mosaic:
// one column per year as wide as that year's total, cut top to bottom into the groups of the split,
// so area is records (or lenders) everywhere on it.

/** How each year's column is cut: by lender type, by lender size, or by what the records are. */
export type Split = "kind" | "size" | "action";
/** What area counts. Lenders only for the kind and size splits: a lender files many kinds of record. */
export type Measure = "records" | "lenders";

/** A lender's size: the records it filed that year (lar_count). */
export type SizeBand = "50000_up" | "5000_49999" | "500_4999" | "100_499" | "under_100";

/** What a record is, from loans.action_taken: the eight codes in five groups. */
export type ActionGroup = "originated" | "approved" | "denied" | "withdrawn" | "purchased";

/** A block of a column: its name, what it holds (for the key and the tooltip) and its colours. */
export interface Group<K extends string = string> {
  readonly key: K;
  readonly label: string;
  readonly gloss: string;
  readonly fill: string;
  /** Ink for a figure, or the pointed-at mark, drawn on the fill. */
  readonly text: string;
}

/** A fill and the ink that reads on it. */
const paint = (fill: CssColor): Pick<Group, "fill" | "text"> => ({ fill, text: labelInk(fill) });

/** Lender types, top to bottom, from the dashboard's shared LENDER_KINDS. */
const KIND_GROUPS: readonly Group<LenderKind>[] = LENDER_KIND_ORDER.map((key) => ({
  key,
  label: LENDER_KINDS[key].plural,
  gloss: LENDER_KINDS[key].gloss,
  ...paint(LENDER_KINDS[key].fill),
}));

/**
 * Size bands, largest at the top, on the sequential ramp in five bins: the darker, the
 * bigger. The reporting thresholds count closed-end loans made, not records, so the under-100
 * band is the nearest the filers table comes to the lenders the 2020-2022 threshold of 100 let off.
 */
export const SIZE_GROUPS: readonly Group<SizeBand>[] = [
  {
    key: "50000_up",
    label: "50,000 records or more",
    gloss: "Lenders that filed 50,000 records or more that year",
    ...paint(palette.sequential.discrete(5)),
  },
  {
    key: "5000_49999",
    label: "5,000 to 49,999",
    gloss: "Lenders that filed 5,000 to 49,999 records that year",
    ...paint(palette.sequential.discrete(4)),
  },
  {
    key: "500_4999",
    label: "500 to 4,999",
    gloss: "Lenders that filed 500 to 4,999 records that year",
    ...paint(palette.sequential.discrete(3)),
  },
  {
    key: "100_499",
    label: "100 to 499",
    gloss: "Lenders that filed 100 to 499 records that year",
    ...paint(palette.sequential.discrete(2)),
  },
  {
    key: "under_100",
    label: "Fewer than 100",
    gloss: "Lenders that filed fewer than 100 records that year",
    ...paint(palette.sequential.discrete(1)),
  },
];

/**
 * Record kinds, top to bottom: loans made at the top, then the applications that did not become
 * loans, then loans bought from another lender, as one can be the same loan as another filer's
 * origination. They are outcomes in no order, so each has a hue of its own: green for a loan made and
 * red for one denied, as a reader expects, and the first colours left for the rest. A preapproval
 * request is a record only when it is denied or approved and not taken up (one that becomes a loan is
 * a loan made), and goes with the applications of that outcome.
 */
export const ACTION_GROUPS: readonly (Group<ActionGroup> & {
  readonly codes: readonly string[];
})[] = [
  {
    key: "originated",
    label: "Loans made",
    gloss: "Applications that became loans (originated)",
    ...paint(palette.categorical[2]),
    codes: ["originated"],
  },
  {
    key: "approved",
    label: "Approved, not taken up",
    gloss: "Applications and preapproval requests approved that the applicant did not take up",
    ...paint(palette.categorical[1]),
    codes: ["approved_not_accepted", "preapproval_approved_not_accepted"],
  },
  {
    key: "denied",
    label: "Denied",
    gloss: "Applications and preapproval requests the lender turned down",
    ...paint(palette.categorical[5]),
    codes: ["denied", "preapproval_denied"],
  },
  {
    key: "withdrawn",
    label: "Withdrawn or incomplete",
    gloss: "Applications withdrawn by the applicant, or closed for incompleteness",
    ...paint(palette.categorical[0]),
    codes: ["withdrawn", "closed_incomplete"],
  },
  {
    key: "purchased",
    label: "Loans bought",
    gloss:
      "Loans the filer bought from another lender: often the same loan as another filer's origination",
    ...paint(palette.categorical[3]),
    codes: ["purchased"],
  },
];

export const SPLITS: Readonly<
  Record<Split, { readonly label: string; readonly groups: readonly Group[] }>
> = {
  kind: { label: "Lender type", groups: KIND_GROUPS },
  size: { label: "Lender size", groups: SIZE_GROUPS },
  action: { label: "What the records are", groups: ACTION_GROUPS },
};

/**
 * The years the closed-end reporting threshold stood at 100 loans instead of 25 (the 2020 rule,
 * vacated in 2022 but not enforced for 2020-2022 data): the filers it let off were nearly all
 * small, so the lender count dips for these three years and the record count barely notices.
 */
export const THRESHOLD = {
  from: 2020,
  to: 2022,
  label: "Threshold 100 loans",
  gloss:
    "For 2020 to 2022 data, lenders that made fewer than 100 closed-end loans in either of the two years before need not report (25 before and since); some reported anyway",
} as const;

/** Lenders of one type and size band in one year, from the filers table. */
export interface FilerCell {
  readonly kind: LenderKind;
  readonly size: SizeBand;
  readonly lenders: number;
  /** The records they filed: sum of lar_count. */
  readonly records: number;
}

/** One activity year of the filers table. */
export interface Filing {
  readonly year: number;
  readonly cells: readonly FilerCell[];
}

/** One year's records by what they are, from loans.action_taken: read only when that split is chosen. */
export interface ActionYear {
  readonly year: number;
  readonly counts: Readonly<Record<ActionGroup, number>>;
}

/** One group's block of a year's column. */
export interface Block {
  /** `${year}:${group.key}`: the same block under either measure, so a switch can tween it. */
  readonly key: string;
  readonly group: Group;
  /** The block's size in the column's measure. */
  readonly value: number;
  /** value / the column's total, 0 to 1. */
  readonly share: number;
  readonly records: number;
  /** Lenders in the group; undefined in the action split, where a lender files many kinds. */
  readonly lenders: number | undefined;
}

/** One year's column. */
export interface Column {
  readonly year: number;
  /** The column's total in its measure: its width is this over the sum of every column's total. */
  readonly total: number;
  readonly records: number;
  /** Every lender that filed for the year; undefined in the action split. */
  readonly lenders: number | undefined;
  /** In the split's group order, top to bottom; a group with nothing in it has a block of 0. */
  readonly blocks: readonly Block[];
}

/**
 * The columns a split and measure draw, oldest year first. The action split always counts records
 * (the measure is ignored) and is empty until `actions` is read; its records are loans rows, which
 * differ from lar_count by a few hundred in 2018.
 */
export function columns(
  filings: readonly Filing[],
  actions: readonly ActionYear[] | undefined,
  split: Split,
  measure: Measure,
): readonly Column[] {
  if (split === "action") {
    if (actions === undefined) return [];
    return actions
      .toSorted((a, b) => a.year - b.year)
      .map((a): Column => {
        const records = ACTION_GROUPS.reduce((sum, g) => sum + a.counts[g.key], 0);
        return {
          year: a.year,
          total: records,
          records,
          lenders: undefined,
          blocks: ACTION_GROUPS.map((group) => ({
            key: `${String(a.year)}:${group.key}`,
            group,
            value: a.counts[group.key],
            share: records === 0 ? 0 : a.counts[group.key] / records,
            records: a.counts[group.key],
            lenders: undefined,
          })),
        };
      });
  }
  const groups: readonly Group<LenderKind | SizeBand>[] =
    split === "kind" ? KIND_GROUPS : SIZE_GROUPS;
  return filings
    .toSorted((a, b) => a.year - b.year)
    .map((f): Column => {
      const tally = groups.map((group) => {
        const mine = f.cells.filter((c) => (split === "kind" ? c.kind : c.size) === group.key);
        return {
          group,
          records: mine.reduce((sum, c) => sum + c.records, 0),
          lenders: mine.reduce((sum, c) => sum + c.lenders, 0),
        };
      });
      const records = tally.reduce((sum, t) => sum + t.records, 0);
      const lenders = tally.reduce((sum, t) => sum + t.lenders, 0);
      const total = measure === "records" ? records : lenders;
      return {
        year: f.year,
        total,
        records,
        lenders,
        blocks: tally.map((t) => {
          const value = measure === "records" ? t.records : t.lenders;
          return {
            key: `${String(f.year)}:${t.group.key}`,
            group: t.group,
            value,
            share: total === 0 ? 0 : value / total,
            records: t.records,
            lenders: t.lenders,
          };
        }),
      };
    });
}
