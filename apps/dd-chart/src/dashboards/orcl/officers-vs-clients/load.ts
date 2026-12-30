import type { Int32, Utf8 } from "apache-arrow";
import { POLICY_CONNECT, STATUSES, TABLE, isStatus, quarterSql, read, sqlText } from "../data";

/** How a dot is drawn: by the type the firm declared, the handful of individuals and others as one. */
export type Group = "company" | "partnership" | "other";

/** "Many" on either axis: the line the two corners of the chart are drawn at. */
export const MANY = 100;

/** One register entry with at least one return. */
export interface Firm {
  readonly id: string;
  /** The entry's name today. */
  readonly name: string;
  /** The same, short enough to stand beside a dot. */
  readonly short: string;
  /** `registrant_type` as declared: Company, Partnership, Individual or Other. Not the legal form. */
  readonly declared: string;
  readonly group: Group;
  /** "On the register" or "Ceased". */
  readonly status: string;
  /**
   * The directors or partners on the entry's profile today: not its lobbyists. 0 for an individual.
   * A ceased entry's is the list it left. These are lines of the list: it has no id of a person.
   */
  readonly officers: number;
  /** Those of them whose role says partner, however it is spelt. */
  readonly partners: number;
  /** Distinct client names on all its returns, case and spacing aside. 0 if every return is nil or blank. */
  readonly clients: number;
  /** Quarters it has a return for. */
  readonly quarters: number;
  /** Those of them in which every return it made is nil. */
  readonly nil: number;
  /** Its first and last quarter with a return, as year × 4 + quarter − 1. */
  readonly first: number;
  readonly last: number;
}

export interface OfficersVsClients {
  /** Most officers first, then most client names. */
  readonly firms: readonly Firm[];
  /** The same entries, those with the same two counts together: they share a place on the chart. */
  readonly cells: readonly (readonly Firm[])[];
  /** How many entries declared each type. */
  readonly groups: Readonly<Record<Group, number>>;
  /** Every line of every list of officers on the register, those of entries with no return too. */
  readonly officers: number;
  /** The entries with many officers and few client names: the firms the chart boxes and the title counts. */
  readonly listers: {
    readonly firms: readonly Firm[];
    /** What they are, in the plural: "law and accountancy firms" while they are the firms known to be. */
    readonly kind: string;
    /** The officers they list between them. */
    readonly officers: number;
    /** The distinct client names they have declared between them. */
    readonly clients: number;
  };
  /** Those with many of both. */
  readonly both: readonly Firm[];
  /** How many have never named a client. */
  readonly never: number;
  /** The longest list of officers among those: the dot the title names. */
  readonly notable: Firm;
  /** The most quarters any entry has a return for. */
  readonly quarters: number;
  /** The fewest and the most clients Policy Connect has named in a quarter since it began to name hundreds. */
  readonly policyConnect: { readonly low: number; readonly high: number };
}

/** Names the rule below leaves too long for a label, by `registrant_id`. */
const SHORT: Readonly<Record<string, string>> = {
  "00124000005zryRAAQ": "EY",
  "00124000006cS3rAAE": "PwC",
  "0014J00000vMMLHQA4": "CMS",
  "0014J00000Rj30gQAB": "DLA Piper",
  "00124000005zm2XAAQ": "PLMR",
  "0012400000600D4AAI": "Hanover",
};

/**
 * The entries known to be law or accountancy firms, by `registrant_id`: the register has no column
 * for a firm's trade, so the chart calls its box that only while every entry in it is one of these.
 */
const LAW_OR_ACCOUNTANCY: ReadonlySet<string> = new Set([
  "00124000005zryRAAQ", // Ernst & Young
  "0012400000AZD9SAAX", // KPMG
  "0012400000MOmJtAAL", // Deloitte
  "00124000006cS3rAAE", // PricewaterhouseCoopers
  "0012400000DKNA2AAP", // Clifford Chance
  "0014J00000vMMLHQA4", // CMS Cameron McKenna Nabarro Olswang
  "0014J000003ZlO8QAK", // Pinsent Masons
  "0014J00000Rj30gQAB", // DLA Piper
  "00124000014uIe6AAE", // Norton Rose Fulbright
  "0014J00000cj59sQAA", // Mishcon de Reya
  "001Tu00000aUFucIAG", // Shoosmiths
  "0014J00000OMs1qQAD", // JMW Solicitors
]);

/**
 * Every entry with a return, with the officers it lists and the client names it has ever declared.
 * `officers` has no date and no person id, so it is today's list beside a count over all quarters.
 */
export async function loadOfficersVsClients(): Promise<OfficersVsClients> {
  // A firm's distinct names, wherever they are counted: `client_name` is one spelling whatever case
  // and spacing the return used.
  const names = `select registrant_id, count(distinct client_name)::int as clients
  from ${TABLE.return_clients} group by all`;
  const [rows, [facts]] = await Promise.all([
    read<{
      id: Utf8;
      name: Utf8;
      declared: Utf8;
      status: Utf8;
      officers: Int32;
      partners: Int32;
      clients: Int32;
      quarters: Int32;
      nil: Int32;
      first: Int32;
      last: Int32;
    }>(
      `with o as (
  select registrant_id, count(*)::int as officers,
    count(*) filter (where officer_role ilike '%par%ner%')::int as partners
  from ${TABLE.officers} group by all
),
c as (${names}),
-- Seven firms show a quarter twice: it is a nil quarter only if every return for it is nil.
q as (
  select registrant_id, quarter_start, bool_and(outcome = 'nil') as nil
  from ${TABLE.returns} group by all
),
t as (
  select registrant_id, count(*)::int as quarters, count(*) filter (where nil)::int as nil,
    min(${quarterSql()}) as first, max(${quarterSql()}) as last
  from q group by all
)
select g.registrant_id as id, g.registrant_name as name, coalesce(g.registrant_type, 'Other') as declared,
  g.status, coalesce(o.officers, 0) as officers, coalesce(o.partners, 0) as partners,
  coalesce(c.clients, 0) as clients, t.quarters, t.nil, t.first, t.last
from ${TABLE.registrants} as g
inner join t using (registrant_id)
left join o using (registrant_id)
left join c using (registrant_id)
order by officers desc, clients desc, name`,
      "entries with a return",
    ),
    // What no row of the first can say: every officer on the register, the names the firms with
    // many officers and few clients share between them (two may name the same client), and
    // Policy Connect's quarters since it began to name hundreds.
    read<{ officers: Int32; clients: Int32; low: Int32; high: Int32 }>(
      `select (select count(*) from ${TABLE.officers})::int as officers,
  (
    select count(distinct client_name) from ${TABLE.return_clients}
    where registrant_id in (
        select registrant_id from ${TABLE.officers} group by all having count(*) >= ${String(MANY)}
      )
      and registrant_id not in (select registrant_id from (${names}) where clients >= ${String(MANY)})
  )::int as clients,
  coalesce(min(n), 0)::int as low, coalesce(max(n), 0)::int as high
from (
  select count(*) as n from ${TABLE.return_clients}
  where registrant_id = ${sqlText(POLICY_CONNECT.id)} and ${quarterSql()} >= ${String(POLICY_CONNECT.from)}
  group by quarter_start
)`,
      "officers on the register",
    ),
  ]);
  if (facts === undefined) throw new Error("No officers on the register");
  const firms = rows.map((r): Firm => ({
    ...r,
    short: SHORT[r.id] ?? r.name.replace(/\s*\(.*\)$/, "").replace(/\s+(LLP|Limited|Ltd\.?)$/i, ""),
    group:
      r.declared === "Company" ? "company" : r.declared === "Partnership" ? "partnership" : "other",
    status: isStatus(r.status) ? STATUSES[r.status] : r.status,
  }));
  const count = (group: Group): number => firms.filter((f) => f.group === group).length;
  const never = firms.filter((f) => f.clients === 0);
  const notable = never[0];
  if (notable === undefined) throw new Error("No entry that has never named a client");
  const cells = new Map<string, Firm[]>();
  for (const f of firms) {
    const key = `${String(f.officers)}:${String(f.clients)}`;
    cells.set(key, [...(cells.get(key) ?? []), f]);
  }
  const listers = firms.filter((f) => f.officers >= MANY && f.clients < MANY);
  return {
    firms,
    cells: [...cells.values()],
    groups: { company: count("company"), partnership: count("partnership"), other: count("other") },
    officers: facts.officers,
    listers: {
      firms: listers,
      kind: listers.every((f) => LAW_OR_ACCOUNTANCY.has(f.id))
        ? "law and accountancy firms"
        : `firms with ${String(MANY)} or more officers`,
      officers: listers.reduce((sum, f) => sum + f.officers, 0),
      clients: facts.clients,
    },
    both: firms.filter((f) => f.officers >= MANY && f.clients >= MANY),
    never: never.length,
    notable,
    quarters: Math.max(...firms.map((f) => f.quarters)),
    policyConnect: { low: facts.low, high: facts.high },
  };
}
