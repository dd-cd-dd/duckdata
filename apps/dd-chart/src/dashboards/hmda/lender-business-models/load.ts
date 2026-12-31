import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import {
  DECIDED,
  isAgency,
  isLenderKind,
  kindSql,
  loadLatestYear,
  tidyName,
  type Agency,
  type Decisions,
  type LenderKind,
} from "../data";

/** Lenders with fewer originations than this are left out: their shares are too noisy to place. */
export const MIN_ORIGINATIONS = 100;

/** One lender in one year: its decided applications and denials, and what it originated. */
export interface Lender extends Decisions {
  readonly lei: string;
  readonly name: string;
  readonly agency: Agency;
  readonly kind: LenderKind;
  readonly originated: number;
  /** Originated loans sold to anyone within the same calendar year. */
  readonly sold: number;
  /** sold / originated, 0 to 1. */
  readonly soldShare: number;
  /** denied / decided, 0 to 1. */
  readonly denialRate: number;
  /** Originations that are second liens: home-equity loans and lines, mostly. */
  readonly secondLiens: number;
  /** First-lien home-purchase applications alone, to separate product mix from strictness. */
  readonly purchase: Decisions;
}

export interface Lenders {
  readonly year: number;
  /** Lenders with at least MIN_ORIGINATIONS originations, largest first. */
  readonly lenders: readonly Lender[];
}

/** The latest year's records counted per lender, then joined to its filing for its name and type. */
export async function loadLenders(): Promise<Lenders> {
  const year = await loadLatestYear();
  const purchase = "loan_purpose = 'home_purchase' and lien_status = 'first_lien'";
  const rows = await fetched<{
    lei: Utf8;
    name: Utf8;
    agency: Utf8;
    kind: Utf8;
    originated: Float64;
    sold: Float64;
    denied: Float64;
    decided: Float64;
    second_liens: Float64;
    purchase_denied: Float64;
    purchase_decided: Float64;
  }>(
    `with l as (
  select lei,
    count_if(action_taken = 'originated')::double as originated,
    count_if(action_taken = 'originated' and purchaser_type <> 'not_sold_in_year')::double as sold,
    count_if(action_taken = 'denied')::double as denied,
    count_if(${DECIDED})::double as decided,
    count_if(action_taken = 'originated' and lien_status = 'subordinate_lien')::double as second_liens,
    count_if(action_taken = 'denied' and ${purchase})::double as purchase_denied,
    count_if(${DECIDED} and ${purchase})::double as purchase_decided
  from lake.data.ffiec.hmda.loans
  where activity_year = ${String(year)}
  group by lei
  having originated >= ${String(MIN_ORIGINATIONS)}
)
select l.*, f.respondent_name as name, f.agency, ${kindSql("f.agency", "f.respondent_name")} as kind
from l join lake.data.ffiec.hmda.filers f on f.activity_year = ${String(year)} and f.lei = l.lei
order by originated desc`,
    { by: "activity_year", values: [year] },
  );
  const lenders = rows.map(
    ({ name, agency, kind, second_liens, purchase_denied, purchase_decided, ...r }): Lender => {
      if (!isAgency(agency) || !isLenderKind(kind))
        throw new Error(`${r.lei} has an unknown agency ${agency} or type ${kind}`);
      return {
        ...r,
        name: tidyName(name),
        agency,
        kind,
        soldShare: r.sold / r.originated,
        denialRate: r.denied / r.decided,
        secondLiens: second_liens,
        purchase: { decided: purchase_decided, denied: purchase_denied },
      };
    },
  );
  return { year, lenders };
}

/** The middle value of a list (0 for none). */
export function median(values: readonly number[]): number {
  const sorted = values.toSorted((a, b) => a - b);
  const mid = (sorted.length - 1) / 2;
  return ((sorted[Math.floor(mid)] ?? 0) + (sorted[Math.ceil(mid)] ?? 0)) / 2;
}
