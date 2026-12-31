import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, once, read } from "../data";

// HMDA lists its mortgage lenders one LEI at a time and gives no parent. GLEIF's ultimate parent,
// joined on that LEI, puts together the lenders that name the same one.

/** The year of HMDA read: the last one filed. */
export const YEAR = 2025;
/** A group is drawn where its lenders beside the largest filed this many records or more. */
export const ADDED = 1_000;

/**
 * Ties in GLEIF that do not hold for the end of 2025, by the child's LEI: each was read against the
 * Philadelphia Fed's HMDA Lender File of 2025, which takes a bank's holder from regulators' records.
 * The first six name the wrong firm, mostly one of a like name; the last names a buyer whose purchase
 * had not closed.
 */
export const NOT_TIES = [
  {
    lei: "54930083D8Q8RK84Y448",
    lender: "America’s Credit Union, Washington",
    why: "names a Texas credit union of the same name",
  },
  {
    lei: "549300PHUZ7U5WPH7Z38",
    lender: "City National Bank of Taylor, Texas",
    why: "names the CNB Financial Corporation of Pennsylvania, not its own holder of that name",
  },
  {
    lei: "549300OA8B0OLDA16R42",
    lender: "Farmers and Merchants National Bank, Illinois",
    why: "names a Maryland holder of a like name",
  },
  {
    lei: "549300X844WCY1CCL322",
    lender: "GSB Mortgage, Texas",
    why: "names Bank of Montreal, which bought another Bank of the West",
  },
  {
    lei: "549300RPDWEFBGPJPW67",
    lender: "First Bank & Trust Company, Oklahoma",
    why: "names BancFirst, but is held by FNBT Bancshares",
  },
  {
    lei: "254900SL0H3ZRSDNV180",
    lender: "Park Bank, Wisconsin",
    why: "names Old National Bancorp, but is held by Golden Oak Bancshares",
  },
  {
    lei: "549300Q4JBLTKDC7J303",
    lender: "Bank of Whittier, California",
    why: "names University Bancorp, which had not yet bought it at the end of 2025",
  },
] as const;

/**
 * The groups of two or more 2025 filers in the Philadelphia Fed's HMDA Lender File: those that share
 * an ORG, its code for the organisation at the end of the year. They hold 411 lenders.
 * https://www.philadelphiafed.org/surveys-and-data/consumer-finance-data/home-mortgage-disclosure-act-lender-file
 */
export const FED_GROUPS = 160;

/**
 * The one lender drawn without a tie, by far the largest known to be missing from a group drawn: the
 * next, Prosperity Home Mortgage, filed 31,081 records to its 297,816. Newrez gives GLEIF the reason NO_LEI in place of a parent; the
 * Fed's file puts it in one organisation with the eight lenders that name Rithm Capital.
 */
const NEWREZ = "549300FNXYY540N23N64";
const RITHM = "549300WNTHGEO5LP2G31";

/**
 * Short names of the parents drawn, checked against `legal_name` of lei_entities on 2026-12-30: that
 * column is 44 MB, too much for 19 labels.
 */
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
  readonly lenders: readonly [Lender, Lender, ...Lender[]];
  /** The records of its lenders together. */
  readonly sum: number;
  /** A lender known to be the group's that names no parent, and so is not in the sum. */
  readonly untied: Lender | undefined;
}

export interface Lenders {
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

/** 159 lenders in 54 groups, and the counts of all 4,782. Some 10.3 MB, 4.8 of them the periods. */
export const loadLenders = once(async (): Promise<Lenders> => {
  // The day a tie began decides, not the snapshot: a lender bought in 2026 filed for 2025 alone.
  const lenders = `with ties as (
  select r.child_lei, any_value(r.parent_lei) as parent_lei, max(p.start_date) as since
  from ${TABLE.relationships} as r
  inner join ${TABLE.relationship_periods} as p
    on p.child_lei = r.child_lei and p.relationship_suffix = 'U'
    and p.period_type = 'RELATIONSHIP_PERIOD'
  where r.relationship_suffix = 'U'
  group by r.child_lei
), lenders as (
  select f.lei, f.respondent_name as name, f.lar_count::int as records,
    (rank() over (order by f.lar_count desc))::int as place,
    t.child_lei is not null as names_parent,
    coalesce(t.since > date '${String(YEAR)}-12-31', false) as later,
    case when t.since <= date '${String(YEAR)}-12-31'
      and f.lei not in (${NOT_TIES.map((t) => `'${t.lei}'`).join(", ")})
      then t.parent_lei else f.lei end as parent
  from ${TABLE.hmda_filers} as f
  left join ties as t on t.child_lei = f.lei
  where f.activity_year = ${String(YEAR)}
)`;
  const [rows, [counts]] = await Promise.all([
    read<{ parent: Utf8; lei: Utf8; name: Utf8; records: Int32; place: Int32 }>(
      `${lenders}
select parent, lei, name, records, place
from lenders
qualify count(*) over (partition by parent) > 1 or lei = '${NEWREZ}'
order by records desc, lei`,
      "lenders that share a parent",
    ),
    read<{ filers: Int32; naming: Int32; later: Int32 }>(
      `${lenders}
select count(*)::int as filers, (count(*) filter (names_parent))::int as naming,
  (count(*) filter (later))::int as later
from lenders`,
      "mortgage lenders",
    ),
  ]);
  if (counts === undefined) throw new Error("No mortgage lenders in the lake");

  const newrez = rows.find((r) => r.lei === NEWREZ && r.parent === NEWREZ);
  const groups = [...new Set(rows.map((r) => r.parent))]
    .flatMap((lei): Group[] => {
      const members = rows.filter((r) => r.parent === lei);
      const [first, second, ...rest] = members.map((m): Lender => ({
        lei: m.lei,
        name: m.name,
        records: m.records,
        rank: m.place,
      }));
      if (first === undefined || second === undefined) return [];
      return [
        {
          lei,
          // A group new to the rows takes the parent's name as it filed it, or else its LEI.
          name: NAMES.get(lei) ?? members.find((m) => m.lei === lei)?.name ?? lei,
          lenders: [first, second, ...rest],
          sum: members.reduce((sum, m) => sum + m.records, 0),
          untied:
            lei === RITHM && newrez !== undefined
              ? { lei: NEWREZ, name: "Newrez", records: newrez.records, rank: newrez.place }
              : undefined,
        },
      ];
    })
    .toSorted((a, b) => b.lenders.length - a.lenders.length || b.sum - a.sum);
  return {
    groups,
    drawn: groups.filter((g) => g.sum - g.lenders[0].records >= ADDED),
    grouped: groups.reduce((sum, g) => sum + g.lenders.length, 0),
    filers: counts.filers,
    naming: counts.naming,
    later: counts.later,
  };
});
