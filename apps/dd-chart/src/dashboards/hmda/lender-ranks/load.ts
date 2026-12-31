import type { Float64, Int32, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import {
  isAgency,
  isLenderKind,
  kindSql,
  loadYears,
  tidyName,
  type Agency,
  type LenderKind,
  type Year,
} from "../data";
import { formatPercent } from "../format";

/** How deep a year's ranking reaches to pick the lenders drawn. */
export const TOP = 10;
/** How deep the first and last years' rankings reach to pick the lines in colour. */
const FIVE = 5;

/** One lender's filing for one year. */
export interface Filing {
  readonly year: number;
  /** 1 is the most records filed that year; ties go to the lower LEI. */
  readonly rank: number;
  /** lar_count: every record filed, denials, withdrawals and purchased loans included. */
  readonly records: number;
  /** The name it filed under that year, tidied. */
  readonly name: string;
  readonly agency: Agency;
  readonly kind: LenderKind;
}

/** A lender, by LEI, that was in some year's top ten. */
export interface Lender {
  readonly lei: string;
  /** In the top FIVE of the first year or of the last: the lines drawn in colour. */
  readonly lead: boolean;
  /** Oldest first; a year it did not file has no filing. */
  readonly filings: readonly Filing[];
  /** The last of them, whose name and kind stand for the lender. */
  readonly latest: Filing;
}

export interface Ranks {
  /** Oldest first. */
  readonly years: readonly Year[];
  /** By latest rank, those still filing in the last year first. */
  readonly lenders: readonly Lender[];
}

/** Every lender ever in a year's top ten by records filed, with each year's filing and rank. */
export async function loadRanks(): Promise<Ranks> {
  const [years, rows] = await Promise.all([
    loadYears(),
    fetched<{
      year: Int32;
      lei: Utf8;
      name: Utf8;
      agency: Utf8;
      kind: Utf8;
      records: Float64;
      rank: Int32;
    }>(`with f as (
  select activity_year::int as year, lei, respondent_name as name, agency,
    ${kindSql("agency", "respondent_name")} as kind, lar_count::double as records,
    (row_number() over (partition by activity_year order by lar_count desc, lei))::int as rank
  from lake.data.ffiec.hmda.filers
)
select * from f qualify min(rank) over (partition by lei) <= ${String(TOP)} order by year`),
  ]);
  const ends = [years[0]?.year, years.at(-1)?.year];
  const lenders = [...new Set(rows.map((r) => r.lei))]
    .flatMap((lei): Lender[] => {
      const own = rows.filter((r) => r.lei === lei);
      const names = own.map((r) => r.name);
      const filings = own.map(({ year, rank, records, name, agency, kind }): Filing => {
        if (!isAgency(agency) || !isLenderKind(kind))
          throw new Error(`${lei} has an unknown agency '${agency}' or kind '${kind}'`);
        return { year, rank, records, name: tidyName(name, names), agency, kind };
      });
      const latest = filings.at(-1);
      const lead = filings.some((f) => ends.includes(f.year) && f.rank <= FIVE);
      return latest ? [{ lei, lead, filings, latest }] : [];
    })
    .toSorted((a, b) => b.latest.year - a.latest.year || a.latest.rank - b.latest.rank);
  return { years, lenders };
}

/** A share of all records: whole percent from 10% up, one decimal below ("25%", "4.9%"). */
export const formatShare = (f: number): string => formatPercent(f, f < 0.1 ? 1 : 0);
