import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, groupBy, once, read } from "../data";

// HMDA lists its mortgage lenders one LEI at a time and gives no parent. GLEIF's ultimate parent,
// joined on that LEI, puts together the lenders that name the same one.

/** A group is drawn where its lenders beside the largest filed this many records or more. */
export const ADDED = 1_000;

/**
 * Lenders whose tie in GLEIF does not hold for the end of 2025: each was read against the
 * Philadelphia Fed's HMDA Lender File of 2025, which takes a bank's holder from regulators' records.
 */
export const NOT_TIES = [
  // America's Credit Union, Washington: names a Texas credit union of the same name.
  "54930083D8Q8RK84Y448",
  // City National Bank of Taylor, Texas: names CNB Financial of Pennsylvania, not its own holder.
  "549300PHUZ7U5WPH7Z38",
  // Farmers and Merchants National Bank, Illinois: names a Maryland holder of a like name.
  "549300OA8B0OLDA16R42",
  // GSB Mortgage, Texas: names Bank of Montreal, which bought another Bank of the West.
  "549300X844WCY1CCL322",
  // First Bank & Trust Company, Oklahoma: names BancFirst, but is held by FNBT Bancshares.
  "549300RPDWEFBGPJPW67",
  // Park Bank, Wisconsin: names Old National Bancorp, but is held by Golden Oak Bancshares.
  "254900SL0H3ZRSDNV180",
  // Bank of Whittier, California: names University Bancorp, which had not yet bought it.
  "549300Q4JBLTKDC7J303",
];

/**
 * The one lender drawn without a tie, by far the largest known to be missing from a group drawn. It
 * gives GLEIF the reason NO_LEI in place of a parent; the Fed's file puts it in one organisation
 * with the eight lenders that name Rithm Capital.
 */
const NEWREZ = "549300FNXYY540N23N64";
const RITHM = "549300WNTHGEO5LP2G31";

/** Short names of the parents drawn: `legal_name` of lei_entities is 44 MB, too much for 19 labels. */
const NAMES: ReadonlyMap<string, string> = new Map([
  ["Q774KI4AW80FHFW33O61", "Wintrust Financial"],
  ["549300CY7WNAHKHYSJ73", "Cornerstone Capital Bank"],
  ["549300C20KZIWPASBC15", "First Continental Mortgage"],
  [RITHM, "Rithm Capital"],
  ["549300U3721PJGQZYY68", "Guaranteed Rate"],
  ["549300R0Z1Q47XRTGO22", "Acrisure"],
  ["54930039UO39UJGI7078", "TowneBank"],
  ["549300VFPAZLNS1R0361", "C&F Financial"],
  ["5493000C01ZX7D35SD85", "Berkshire Hathaway"],
  ["DRBV4N1ERQLEMIF11G78", "Redwood Trust"],
  ["254900JXCS783CPF1D02", "RCN Capital"],
  ["5493002QRULT2T40BH09", "CommunityAmerica Credit Union"],
  ["549300N1YEXP02MHBR47", "Wright-Patt Credit Union"],
  ["5493008RNHC5I1E3IZ56", "Broadview Credit Union"],
  ["549300DJNFFZIRZA8J84", "Hanna Holdings"],
  ["ES7IP3U3RHIGC71XBU11", "Royal Bank of Canada"],
  ["549300DHNDQ42LHI3308", "University Bancorp"],
  ["J66MZFCNJPP3PERHZW54", "Washington Trust Bancorp"],
  ["549300ZMWSV3XTQGUA75", "Canandaigua National"],
]);

export interface Lender {
  readonly lei: string;
  /** As the lender typed it in its HMDA filing. */
  readonly name: string;
  /** Records filed for the year: applications, whatever became of them, and loans bought. */
  readonly records: number;
  /** Its place among all the lenders of the year by records, 1 the most. */
  readonly rank: number;
}

export interface Group {
  /** The ultimate parent's LEI, and its short name. */
  readonly lei: string;
  readonly name: string;
  /** The lenders tied to it, the most records first; the parent is among them where it files. */
  readonly lenders: readonly [Lender, ...Lender[]];
  /** The records of its lenders together. */
  readonly sum: number;
  /** A lender known to be the group's that names no parent, and so is not in the sum. */
  readonly untied: Lender | undefined;
}

export interface Lenders {
  /** The last year filed. */
  readonly year: number;
  /** Every group of two or more lenders: the most lenders first, then the most records. */
  readonly groups: readonly Group[];
  /** Those drawn: see ADDED. */
  readonly drawn: readonly Group[];
  /** The lenders in all the groups. */
  readonly grouped: number;
  /** The lenders that filed for the year, and how many of them name an ultimate parent. */
  readonly filers: number;
  readonly naming: number;
  /** The ties that began after the year, which are left out. */
  readonly later: number;
}

export const loadLenders = once(async (): Promise<Lenders> => {
  // The day a tie began decides, not the snapshot: a lender bought in 2026 filed for 2025 alone.
  const rows = await read<{
    parent: Utf8;
    lei: Utf8;
    name: Utf8;
    records: Int32;
    rank: Int32;
    year: Int32;
    filers: Int32;
    naming: Int32;
    later: Int32;
  }>(
    `with lenders as (
  select f.lei, f.respondent_name as name, f.lar_count::int as records,
    f.activity_year::int as year, t.parent_lei, year(t.start_date) as since,
    case when since <= f.activity_year and f.lei not in ('${NOT_TIES.join("', '")}')
      then t.parent_lei else f.lei end as parent
  from ${TABLE.hmda_filers} as f
  left join ${TABLE.relationship_periods} as t
    on t.child_lei = f.lei and t.relationship_suffix = 'U' and t.period_type = 'RELATIONSHIP_PERIOD'
  where f.activity_year = (select max(activity_year) from ${TABLE.hmda_filers})
)
select parent, lei, name, records, year,
  (rank() over (order by records desc))::int as rank,
  (count(*) over ())::int as filers,
  (count(parent_lei) over ())::int as naming,
  (count(*) filter (since > year) over ())::int as later
from lenders
qualify count(*) over (partition by parent) > 1 or lei = '${NEWREZ}'
order by records desc, lei`,
    "lenders that share a parent",
  );
  const [any] = rows;
  if (any === undefined) throw new Error("No mortgage lenders in the lake");

  const groups = [...groupBy(rows, (r) => r.parent)]
    .flatMap(([lei, [largest, ...rest]]): Group[] => {
      if (largest === undefined || rest.length === 0) return [];
      const lenders = [largest, ...rest] as const;
      return [
        {
          lei,
          name:
            NAMES.get(lei) ??
            lenders.find((l) => l.lei === lei)?.name ??
            `${largest.name}’s parent`,
          lenders,
          sum: lenders.reduce((sum, l) => sum + l.records, 0),
          untied:
            lei === RITHM ? rows.find((r) => r.lei === NEWREZ && r.parent === NEWREZ) : undefined,
        },
      ];
    })
    .toSorted((a, b) => b.lenders.length - a.lenders.length || b.sum - a.sum);
  return {
    year: any.year,
    groups,
    drawn: groups.filter((g) => g.sum - g.lenders[0].records >= ADDED),
    grouped: groups.reduce((sum, g) => sum + g.lenders.length, 0),
    filers: any.filers,
    naming: any.naming,
    later: any.later,
  };
});
