import type { Bool, Int32, Utf8 } from "apache-arrow";
import { TABLE, TEST_ENTRY, quarterSql, read, sqlText } from "../data";

/**
 * The three places the Registrar publishes one declaration, in the order the chart stacks them, each
 * with the clean table that holds it.
 */
export const PUBLICATIONS = {
  return: {
    label: "Return on the firm's profile",
    short: "Return",
    many: "Returns",
    place: "on the return",
    table: "return_clients",
  },
  page: {
    label: "Client's page",
    short: "Page",
    many: "Client pages",
    place: "on the client's page",
    table: "client_page_registrants",
  },
  file: {
    label: "Quarterly file",
    short: "File",
    many: "Quarterly files",
    place: "in the quarterly file",
    table: "quarterly_file_clients",
  },
} as const;
export type Publication = keyof typeof PUBLICATIONS;
export const ORDER: readonly Publication[] = ["return", "page", "file"];

/** A key: one firm, one quarter, one exact client name. */
export interface Example {
  /** The register entry: two entries can bear one name, a profile and a firm only the files have. */
  readonly id: string;
  readonly firm: string;
  readonly client: string;
  /** year × 4 + quarter − 1. */
  readonly quarter: number;
  /** How many keys of this combination the entry has in the quarters compared. */
  readonly firmKeys: number;
}

/** The keys that the same publications hold: one of the seven ways three sets can overlap. */
export interface Combination {
  /** "return+file": the publications that hold the keys. */
  readonly id: string;
  readonly held: Readonly<Record<Publication, boolean>>;
  readonly keys: number;
  /** Register entries with such a key in any of the quarters: firms, and names only the files have. */
  readonly entries: number;
  /** Keys with a property that may explain where they are missing: counts, not proven reasons. */
  readonly counts: {
    /** On the return under a name no client record bears, so no client's page can list it. */
    readonly noClientRecord: number;
    /** On the return, while the page of the client's record lists the firm in other quarters only. */
    readonly pageElsewhere: number;
    /** The return draws a `Funded by` block for the name. */
    readonly fundersShown: number;
    /** In the file for an entry that has no profile, and so no return to show. */
    readonly noProfile: number;
    /** The entries those keys belong to. */
    readonly noProfileFirms: number;
    /** In the file under the Registrar's own test entry, which is no firm. */
    readonly test: number;
    /** Not on the return, which has a name for the same firm and quarter that the file lacks. */
    readonly returnNamesAnother: number;
    /** In the file, while the firm's return for the quarter says nil. */
    readonly nil: number;
    /** Not in the file, which has a name for the same firm and quarter that the return lacks. */
    readonly fileNamesAnother: number;
  };
  /** Keys in each of `Agreement.quarters`. */
  readonly byQuarter: readonly number[];
  /** The three entries with the most such keys, and the first key of each; none for the agreed keys. */
  readonly examples: readonly Example[];
}

export interface Agreement {
  /** The quarters that have a whole quarterly file, oldest first. */
  readonly quarters: readonly number[];
  /** Distinct keys in any of the three. */
  readonly total: number;
  /** Register entries with a key. */
  readonly entries: number;
  /** The keys all three hold. */
  readonly agreed: Combination;
  /** The other combinations, most keys first. */
  readonly differing: readonly Combination[];
  /** Their keys together, and the register entries that have one. */
  readonly differ: number;
  readonly differEntries: number;
  /** Each publication alone: its distinct keys, and the rows of its table in the same quarters. */
  readonly sets: readonly {
    readonly publication: Publication;
    readonly keys: number;
    readonly rows: number;
  }[];
  /** The rows of the three tables added together, in the quarters compared. */
  readonly rows: number;
  /** The three tables whole, every quarter and fragment: their rows added, and the distinct keys in them. */
  readonly whole: { readonly rows: number; readonly keys: number };
  /** The quarters that have a return, by the quarterly file each has. */
  readonly coverage: {
    readonly quarters: number;
    /** The index links a file that could not be collected, in the years `unreadFrom` to `unreadTo`. */
    readonly unread: number;
    readonly unreadFrom: number;
    readonly unreadTo: number;
    /** The file held is a fragment. */
    readonly fragments: number;
    /** The index links no file. */
    readonly noFile: number;
  };
}

/** The quarters to compare: a fragment of a file would make every other firm look missing. */
const FULL = `select distinct quarter_start from ${TABLE.quarterly_file_clients} where not partial_file`;
/**
 * `k`: one row per key in any publication, with which hold it and what the return and the file say
 * of it. No null leaves it: a key a publication lacks has false and '' for that publication's columns.
 * `listed` is every quarter a client's page lists a firm in, the quarters not compared here too.
 */
const KEYS = `with r as (
  select registrant_id, quarter_start, client_name, min(registrant_name) as firm,
    min(client_id) as client_id,
    bool_or(client_id is null) as no_client_record, bool_or(funders_shown) as funders_shown
  from ${TABLE.return_clients} where quarter_start in (${FULL}) group by all
), p as (
  select registrant_id, quarter_start, client_name, min(registrant_name) as firm
  from ${TABLE.client_page_registrants} where quarter_start in (${FULL}) group by all
), f as (
  select registrant_id, quarter_start, client_name, min(name_in_file) as firm,
    min(return_shows) as return_shows
  from ${TABLE.quarterly_file_clients} where quarter_start in (${FULL}) group by all
), u as (
  select registrant_id, quarter_start, client_name from r
  union select registrant_id, quarter_start, client_name from p
  union select registrant_id, quarter_start, client_name from f
), listed as (
  select distinct client_id, registrant_id, quarter_start from ${TABLE.client_page_registrants}
), lists as (
  select client_id, registrant_id, count(*) as quarters from listed group by all
), j as (
  select u.registrant_id, ${quarterSql("u.quarter_start")} as quarter, u.client_name,
    r.firm is not null as in_return, p.firm is not null as in_page, f.firm is not null as in_file,
    coalesce(r.firm, p.firm, f.firm) as firm,
    coalesce(r.no_client_record, false) as no_client_record,
    coalesce(r.funders_shown, false) as funders_shown,
    coalesce(f.return_shows, '') as return_shows,
    coalesce(lists.quarters, 0) > 0 and listed.client_id is null as page_elsewhere
  from u
  left join r using (registrant_id, quarter_start, client_name)
  left join p using (registrant_id, quarter_start, client_name)
  left join f using (registrant_id, quarter_start, client_name)
  left join lists on lists.client_id = r.client_id and lists.registrant_id = u.registrant_id
  left join listed on listed.client_id = r.client_id and listed.registrant_id = u.registrant_id
    and listed.quarter_start = u.quarter_start
), k as (
  select *,
    bool_or(in_file and not in_return) over (partition by registrant_id, quarter) as file_names_another,
    bool_or(in_return and not in_file) over (partition by registrant_id, quarter) as return_names_another
  from j
)`;

const idOf = (row: { in_return: boolean; in_page: boolean; in_file: boolean }): string =>
  [row.in_return ? "return" : "", row.in_page ? "page" : "", row.in_file ? "file" : ""]
    .filter((name) => name !== "")
    .join("+");

/**
 * How far `return_clients`, `client_page_registrants` and `quarterly_file_clients` agree on who
 * lobbied for whom, in the quarters that have a whole file. A key is a firm, a quarter and the exact
 * client name, so a respelling is a difference.
 */
export async function loadAgreement(): Promise<Agreement> {
  const [combinations, quarterly, examples, tables, coverage] = await Promise.all([
    read<{
      in_return: Bool;
      in_page: Bool;
      in_file: Bool;
      keys: Int32;
      entries: Int32;
      no_client_record: Int32;
      page_elsewhere: Int32;
      funders_shown: Int32;
      no_profile: Int32;
      no_profile_firms: Int32;
      test: Int32;
      nil: Int32;
      file_names_another: Int32;
      return_names_another: Int32;
      all_entries: Int32;
      differ_entries: Int32;
    }>(
      `${KEYS}
select in_return, in_page, in_file, count(*)::int as keys, count(distinct registrant_id)::int as entries,
  count(*) filter (where no_client_record)::int as no_client_record,
  count(*) filter (where page_elsewhere)::int as page_elsewhere,
  count(*) filter (where funders_shown)::int as funders_shown,
  count(*) filter (where return_shows = 'no_profile')::int as no_profile,
  count(distinct registrant_id) filter (where return_shows = 'no_profile')::int as no_profile_firms,
  count(*) filter (where registrant_id = ${sqlText(TEST_ENTRY)})::int as test,
  count(*) filter (where return_shows = 'nil')::int as nil,
  count(*) filter (where not in_file and file_names_another)::int as file_names_another,
  count(*) filter (where not in_return and return_names_another)::int as return_names_another,
  (select count(distinct registrant_id) from k)::int as all_entries,
  (select count(distinct registrant_id) from k where not (in_return and in_page and in_file))::int as differ_entries
from k group by all order by keys desc`,
      "keys in the three publications",
    ),
    read<{ in_return: Bool; in_page: Bool; in_file: Bool; quarter: Int32; keys: Int32 }>(
      `${KEYS}
select quarter, in_return, in_page, in_file, count(*)::int as keys from k group by all order by quarter`,
      "keys by quarter",
    ),
    // Of each combination but the agreed one: the three entries with the most keys, and the first key of each.
    read<{
      in_return: Bool;
      in_page: Bool;
      in_file: Bool;
      registrant_id: Utf8;
      firm: Utf8;
      client_name: Utf8;
      quarter: Int32;
      firm_keys: Int32;
    }>(
      `${KEYS}
select in_return, in_page, in_file, registrant_id, firm, client_name, quarter, firm_keys::int as firm_keys
from (
  select *,
    row_number() over (partition by in_return, in_page, in_file, registrant_id order by quarter, client_name) as nth,
    count(*) over (partition by in_return, in_page, in_file, registrant_id) as firm_keys
  from k where not (in_return and in_page and in_file)
)
where nth = 1
qualify row_number() over (partition by in_return, in_page, in_file order by firm_keys desc, firm, registrant_id) <= 3
order by firm_keys desc, firm, registrant_id`,
      "example keys",
    ),
    read<{ returns: Int32; pages: Int32; files: Int32; whole_rows: Int32; whole_keys: Int32 }>(
      `select
  (select count(*) from ${TABLE.return_clients} where quarter_start in (${FULL}))::int as returns,
  (select count(*) from ${TABLE.client_page_registrants} where quarter_start in (${FULL}))::int as pages,
  (select count(*) from ${TABLE.quarterly_file_clients} where quarter_start in (${FULL}))::int as files,
  ((select count(*) from ${TABLE.return_clients}) + (select count(*) from ${TABLE.client_page_registrants})
    + (select count(*) from ${TABLE.quarterly_file_clients}))::int as whole_rows,
  (select count(*) from (
    select registrant_id, quarter_start, client_name from ${TABLE.return_clients}
    union select registrant_id, quarter_start, client_name from ${TABLE.client_page_registrants}
    union select registrant_id, quarter_start, client_name from ${TABLE.quarterly_file_clients}
  ))::int as whole_keys`,
      "rows of the three tables",
    ),
    // Every quarter that has a return, by the file the Registrar's index links for it.
    read<{
      quarters: Int32;
      unread: Int32;
      unread_from: Int32;
      unread_to: Int32;
      fragments: Int32;
      no_file: Int32;
    }>(
      `with q as (
  select distinct quarter_start from ${TABLE.returns}
), b as (
  select quarter_start, max(rows_held) as rows_held from ${TABLE.bulk_files}
  where contents = 'clients' and quarter_start is not null group by all
), f as (
  select quarter_start, bool_and(partial_file) as fragment from ${TABLE.quarterly_file_clients} group by all
)
select count(*)::int as quarters,
  count(*) filter (where b.rows_held = 0)::int as unread,
  coalesce(min(year(q.quarter_start)) filter (where b.rows_held = 0), 0)::int as unread_from,
  coalesce(max(year(q.quarter_start)) filter (where b.rows_held = 0), 0)::int as unread_to,
  count(*) filter (where f.fragment)::int as fragments,
  count(*) filter (where b.quarter_start is null)::int as no_file
from q left join b using (quarter_start) left join f using (quarter_start)`,
      "quarters with a return",
    ),
  ]);

  const quarters = [...new Set(quarterly.map((q) => q.quarter))];
  const all = combinations.map((c): Combination => {
    const id = idOf(c);
    return {
      id,
      held: { return: c.in_return, page: c.in_page, file: c.in_file },
      keys: c.keys,
      entries: c.entries,
      counts: {
        noClientRecord: c.no_client_record,
        pageElsewhere: c.page_elsewhere,
        fundersShown: c.funders_shown,
        noProfile: c.no_profile,
        noProfileFirms: c.no_profile_firms,
        test: c.test,
        nil: c.nil,
        fileNamesAnother: c.file_names_another,
        returnNamesAnother: c.return_names_another,
      },
      byQuarter: quarters.map(
        (quarter) => quarterly.find((q) => q.quarter === quarter && idOf(q) === id)?.keys ?? 0,
      ),
      examples: examples
        .filter((e) => idOf(e) === id)
        .map((e) => ({
          id: e.registrant_id,
          firm: e.firm,
          client: e.client_name,
          quarter: e.quarter,
          firmKeys: e.firm_keys,
        })),
    };
  });
  const agreed = all.find((c) => ORDER.every((p) => c.held[p]));
  if (agreed === undefined) throw new Error("No key is in all three publications");
  const differing = all.filter((c) => c !== agreed);
  const rows = {
    return: tables[0]?.returns ?? 0,
    page: tables[0]?.pages ?? 0,
    file: tables[0]?.files ?? 0,
  };
  const sets = ORDER.map((publication) => ({
    publication,
    keys: all.filter((c) => c.held[publication]).reduce((sum, c) => sum + c.keys, 0),
    rows: rows[publication],
  }));
  return {
    quarters,
    total: all.reduce((sum, c) => sum + c.keys, 0),
    entries: combinations[0]?.all_entries ?? 0,
    agreed,
    differing,
    differ: differing.reduce((sum, c) => sum + c.keys, 0),
    differEntries: combinations[0]?.differ_entries ?? 0,
    sets,
    rows: sets.reduce((sum, s) => sum + s.rows, 0),
    whole: { rows: tables[0]?.whole_rows ?? 0, keys: tables[0]?.whole_keys ?? 0 },
    coverage: {
      quarters: coverage[0]?.quarters ?? 0,
      unread: coverage[0]?.unread ?? 0,
      unreadFrom: coverage[0]?.unread_from ?? 0,
      unreadTo: coverage[0]?.unread_to ?? 0,
      fragments: coverage[0]?.fragments ?? 0,
      noFile: coverage[0]?.no_file ?? 0,
    },
  };
}
