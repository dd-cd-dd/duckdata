import type { Float64, Utf8 } from "apache-arrow";
import { fetched } from "../../../access";
import { ink, palette } from "../../../palette";
import { DECIDED, isAgency, loadYears, tidyName, type Agency, type Decisions } from "../data";

/**
 * The dot colours: supervisors folded into four groups. The three bank regulators (FDIC, OCC, the
 * Fed) are one grey group, since their lenders' medians are within a few points of each other on
 * both axes; the two arms of the U get the strong hues, the ones the ranks chart gives them: red
 * for the non-bank mortgage companies, blue for the depositors' side. Plotly's blue, red and green
 * with ink.mixed, validated on white over all pairs: worst CVD ΔE 11.2 (grey to green, deutan),
 * normal 19.1.
 */
export interface Group {
  readonly key: "hud" | "ncua" | "banks" | "cfpb";
  readonly label: string;
  /** Who the supervisor's lenders are, for the key and the table. */
  readonly gloss: string;
  readonly agencies: readonly Agency[];
  readonly fill: string;
}

export const GROUPS: readonly Group[] = [
  {
    key: "hud",
    label: "Mortgage companies (HUD)",
    gloss: "Independent non-bank mortgage lenders, which file through HUD",
    agencies: ["hud"],
    fill: palette.categorical[2],
  },
  {
    key: "banks",
    label: "Banks (FDIC, OCC, Fed)",
    gloss:
      "Banks and thrifts under $10 billion in assets, supervised by the FDIC, the OCC or the Federal Reserve",
    agencies: ["fdic", "occ", "frb"],
    fill: ink.mixed,
  },
  {
    key: "cfpb",
    label: "The largest (CFPB)",
    gloss:
      "Banks and credit unions over $10 billion in assets, and a few large non-banks, which file through the CFPB",
    agencies: ["cfpb"],
    fill: palette.categorical[3],
  },
  {
    key: "ncua",
    label: "Credit unions (NCUA)",
    gloss: "Credit unions under $10 billion in assets, supervised by the NCUA",
    agencies: ["ncua"],
    fill: palette.categorical[0],
  },
];

/** Lenders with fewer originations than this are left out: their shares are too noisy to place. */
export const MIN_ORIGINATIONS = 100;

/** One lender in one year: its decided applications and denials, and what it originated. */
export interface Lender extends Decisions {
  readonly lei: string;
  readonly name: string;
  readonly agency: Agency;
  readonly group: Group;
  readonly originated: number;
  /** Originated loans sold to anyone within the same calendar year. */
  readonly sold: number;
  /** sold / originated, 0 to 1. */
  readonly soldShare: number;
  /** denied / decided, 0 to 1. */
  readonly denialRate: number;
  /** Originations that are second liens: home-equity loans and lines, mostly. */
  readonly secondLiens: number;
  /** Decisions and denials among first-lien home-purchase applications alone. */
  readonly purchase: Decisions;
}

export interface Lenders {
  readonly year: number;
  /** Lenders with at least MIN_ORIGINATIONS originations, largest first. */
  readonly lenders: readonly Lender[];
  /** Every lender that filed that year, including those left out. */
  readonly filed: number;
}

/**
 * The latest year's records counted per lender, with its name and supervisor from the filers:
 * originations, those sold within the year, decisions and denials, and the same for first-lien
 * home purchases alone, to separate product mix from strictness. Reads that year's lei,
 * action_taken, purchaser_type, lien_status and loan_purpose (about 15 MiB), counted per lender
 * before the filers are joined on.
 */
export async function loadLenders(): Promise<Lenders> {
  const latest = (await loadYears()).at(-1);
  if (latest === undefined) throw new Error("lake.data.ffiec.hmda.filers holds no years");
  const y = String(latest.year);
  const purchase = "loan_purpose = 'home_purchase' and lien_status = 'first_lien'";
  const rows = await fetched<{
    lei: Utf8;
    name: Utf8;
    agency: Utf8;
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
    count(*) filter (where action_taken = 'originated')::double as originated,
    count(*) filter (where action_taken = 'originated' and purchaser_type <> 'not_sold_in_year')::double as sold,
    count(*) filter (where action_taken = 'denied')::double as denied,
    count(*) filter (where ${DECIDED})::double as decided,
    count(*) filter (where action_taken = 'originated' and lien_status = 'subordinate_lien')::double as second_liens,
    count(*) filter (where action_taken = 'denied' and ${purchase})::double as purchase_denied,
    count(*) filter (where ${DECIDED} and ${purchase})::double as purchase_decided
  from lake.data.ffiec.hmda.loans
  where activity_year = ${y}
  group by lei
  having originated >= ${String(MIN_ORIGINATIONS)}
)
select l.lei, f.respondent_name as name, f.agency, l.* exclude (lei)
from l join lake.data.ffiec.hmda.filers f on f.activity_year = ${y} and f.lei = l.lei
order by originated desc`,
    { by: "activity_year", values: [latest.year] },
  );
  const lenders = rows.map((r): Lender => {
    const agency = r.agency;
    const group = isAgency(agency) ? GROUPS.find((g) => g.agencies.includes(agency)) : undefined;
    if (!isAgency(agency) || group === undefined)
      throw new Error(`${r.lei} has an unknown agency ${agency}`);
    return {
      lei: r.lei,
      name: tidyName(r.name),
      agency,
      group,
      originated: r.originated,
      sold: r.sold,
      denied: r.denied,
      decided: r.decided,
      soldShare: r.sold / r.originated,
      denialRate: r.denied / r.decided,
      secondLiens: r.second_liens,
      purchase: { decided: r.purchase_decided, denied: r.purchase_denied },
    };
  });
  return { year: latest.year, lenders, filed: latest.filers };
}

/** The middle value of a list (0 for none). */
export function median(values: readonly number[]): number {
  const sorted = values.toSorted((a, b) => a - b);
  const mid = sorted.length / 2;
  return sorted.length === 0
    ? 0
    : sorted.length % 2 === 1
      ? (sorted[Math.floor(mid)] ?? 0)
      : ((sorted[mid - 1] ?? 0) + (sorted[mid] ?? 0)) / 2;
}
