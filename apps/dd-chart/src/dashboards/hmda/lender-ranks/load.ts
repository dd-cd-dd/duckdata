import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { palette } from "../../../palette";
import { isAgency, loadYears, tidyName, type Agency, type Year } from "../data";
import { formatPercent } from "../format";

/**
 * What the lender's own latest name says it is: a bank or credit union, or anything else. The
 * supervisor cannot say this (the CFPB supervises the biggest banks and big non-banks alike), and
 * for the lenders drawn here the name is unambiguous: every bank and credit union says so.
 */
export type Kind = "bank" | "other";

/** Plotly's first two categorical hues; on white they clear ΔE 34 normal and 29 under protan CVD. */
export const KINDS: Readonly<Record<Kind, { readonly label: string; readonly stroke: string }>> = {
  bank: { label: "Banks and credit unions", stroke: palette.categorical[0] },
  other: { label: "Non-bank lenders", stroke: palette.categorical[2] },
};

/** How deep a year's ranking reaches to pick the lenders drawn. */
export const TOP = 10;
/** How deep the first and last years' rankings reach to pick the lines in colour. */
export const FIVE = 5;

/** One lender's filing for one year. */
export interface Filing {
  readonly year: number;
  /** 1 is the most records filed that year; ties go to the lower LEI. */
  readonly rank: number;
  /** lar_count: every record filed, denials, withdrawals and purchased loans included. */
  readonly records: number;
  /** respondent_name as typed by the filer that year. */
  readonly name: string;
  readonly agency: Agency;
}

/** A lender, by LEI, that was in some year's top ten. */
export interface Lender {
  readonly lei: string;
  /** Its latest name, tidied. */
  readonly label: string;
  readonly kind: Kind;
  /** In the top FIVE of the first year or of the last: the lines drawn in colour. */
  readonly lead: boolean;
  /** Oldest first; a year it did not file has no filing. */
  readonly filings: readonly Filing[];
  readonly latest: Filing;
}

export interface Ranks {
  /** Oldest first. */
  readonly years: readonly Year[];
  /** By latest rank, those still filing in the last year first. */
  readonly lenders: readonly Lender[];
}

/**
 * Every lender that was ever in a year's top ten by records filed, with each year's filing and
 * rank: the whole filers table (39k rows, 2 MB) ranked in SQL, about 140 rows back.
 */
export async function loadRanks(): Promise<Ranks> {
  const years = await loadYears();
  const rows = await fetched<{
    year: Int32;
    lei: Utf8;
    name: Utf8;
    agency: Utf8;
    records: Float64;
    rank: Int32;
  }>(`with f as (
  select activity_year::int as year, lei, respondent_name as name, agency, lar_count::double as records,
    (row_number() over (partition by activity_year order by lar_count desc, lei))::int as rank
  from lake.data.ffiec.hmda.filers
)
select * from f where lei in (select lei from f where rank <= ${String(TOP)}) order by lei, year`);
  const byLei = new Map<string, Filing[]>();
  for (const { lei, agency, ...row } of rows) {
    if (!isAgency(agency)) throw new Error(`${lei} has an unknown agency '${agency}'`);
    byLei.set(lei, [...(byLei.get(lei) ?? []), { ...row, agency }]);
  }
  const [first, last] = [years[0]?.year, years.at(-1)?.year];
  const lenders = [...byLei]
    .flatMap(([lei, filings]): Lender[] => {
      const latest = filings.at(-1);
      if (latest === undefined) return [];
      return [
        {
          lei,
          label: tidyName(
            latest.name,
            filings.map((f) => f.name),
          ),
          kind: /\bbank\b|credit union/i.test(latest.name) ? "bank" : "other",
          lead: filings.some((f) => (f.year === first || f.year === last) && f.rank <= FIVE),
          filings,
          latest,
        },
      ];
    })
    .toSorted(
      (a, b) =>
        Number(b.latest.year === last) - Number(a.latest.year === last) ||
        a.latest.rank - b.latest.rank,
    );
  if (lenders.length === 0) throw new Error("the filers table returned no lenders");
  return { years, lenders };
}

/** A share of all records: whole percent from 10% up, one decimal below ("25%", "4.9%"). */
export const formatShare = (f: number): string => formatPercent(f, f < 0.1 ? 1 : 0);
