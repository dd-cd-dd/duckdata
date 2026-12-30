import type { Int32, Utf8 } from "apache-arrow";
import {
  POLICY_CONNECT,
  TABLE,
  TEST_ENTRY,
  foldedNameSql,
  once,
  quarterSql,
  read,
  sqlText,
  type Status,
} from "../data";
import { formatCount, formatQuarter, formatQuarters, plural } from "../format";

// What "a client" counts: the declarations on the returns counted five ways, the same declarations
// as two other tables hold them, and one company's spellings up close. A client has no identifier,
// so none of the counts is of organisations.

/** The folded name (`foldedNameSql`) whose spellings the second panel shows. */
const EXAMPLE = "pfizer";
/** The 'Funded by' box is rare before the first of these years and common from the second. */
const FUNDED = { before: 2020, since: 2022 } as const;
/** `registrants.status` of a firm that only a file names: it has no page of its own. */
const NO_PAGE = "no_profile" satisfies Status;

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
/** A small count in words, as a sentence wants it: "four". */
export const inWords = (n: number): string => NUMBERS[n] ?? formatCount(n);

/** One mark of the ladder. */
export interface Count {
  readonly id:
    | "declarations"
    | "pages"
    | "files"
    | "pairs"
    | "names"
    | "folded"
    | "latest"
    | "organisations";
  /**
   * `rung`: a count of the returns; `copy`: the same declarations as another table holds them;
   * `none`: what cannot be counted, an empty track.
   */
  readonly kind: "rung" | "copy" | "none";
  /** What is counted, in a few words: the tooltip's heading and the table's first cell. */
  readonly name: string;
  /** Beside the name on the chart; a copy shows only this. "" for none. */
  readonly gloss: string;
  /** The count; for `none`, the end of the scale, which its track spans. */
  readonly value: number;
  /** A few words after the value at the bar's end; "" for none. */
  readonly after: string;
  /** How it is counted, in one line. */
  readonly how: string;
}

/** One client name that folds to the example's. */
export interface Spelling {
  readonly name: string;
  readonly declarations: number;
  /** The firms that declared it. */
  readonly firms: number;
  /** year × 4 + quarter − 1, of its first and last declaration. */
  readonly first: number;
  readonly last: number;
}

export interface Counting {
  /** The marks of the ladder, top to bottom. */
  readonly counts: readonly Count[];
  /** The most and the fewest of its rungs: the ends of the title. */
  readonly high: number;
  readonly low: number;
  /** The first and the last quarter with a return that names a client. */
  readonly first: number;
  readonly last: number;
  readonly example: {
    /** Most declarations first. */
    readonly spellings: readonly Spelling[];
    /** Of all the spellings together: firms are distinct, so not the sum of the spellings'. */
    readonly declarations: number;
    readonly firms: number;
    readonly first: number;
    readonly last: number;
  };
  /** The three tables added, which is no count of anything. */
  readonly added: number;
  /**
   * What the quarterly files hold beside whole quarters of firms with a page: the files that are
   * fragments and the declarations in them, the firms with no page of their own, and the name of
   * the Registrar's test entry, which is none of those firms, "" where no file has it.
   */
  readonly files: {
    readonly fragments: number;
    readonly inFragments: number;
    readonly noPageFirms: number;
    readonly test: string;
  };
  /** The quarters with a whole quarterly file, the declarations any of the three tables holds for them, and those all three hold. */
  readonly agreement: {
    readonly quarters: number;
    readonly found: number;
    readonly agreed: number;
  };
  readonly names: number;
  /** Spellings exactly as typed, before case and spacing are set aside. */
  readonly typed: number;
  /** Names on more than one firm's returns, names in one quarter only, and those Policy Connect declares. */
  readonly shared: number;
  readonly oneQuarter: number;
  readonly policyConnect: number;
  /** The register's own list of client records. */
  readonly records: number;
  /** Declarations with a 'Funded by' text, and the fewest and most in a year early and late. */
  readonly funded: {
    readonly declarations: number;
    readonly of: number;
    readonly early: { readonly before: number; readonly low: number; readonly high: number };
    readonly late: { readonly since: number; readonly low: number; readonly high: number };
  };
}

/** Every declaration with its quarter and its folded name. */
const DECLARATIONS = `d as (
  select registrant_id, client_name, client_name_as_listed, funded_by, ${quarterSql()} as q,
    ${foldedNameSql("client_name")} as folded
  from ${TABLE.return_clients}
)`;
/** The quarters to compare the three tables in: a fragment of a file would make every other firm look missing. */
const WHOLE = `select quarter_start from ${TABLE.quarterly_file_clients} group by quarter_start having not bool_or(partial_file)`;
const held = (table: string, mark: string): string =>
  `select registrant_id, quarter_start, client_name, ${mark} from ${table} where quarter_start in (${WHOLE})`;

export const loadCounting = once(async (): Promise<Counting> => {
  const [counts, files, spellings, agreement, funded] = await Promise.all([
    read<{
      declarations: Int32;
      pairs: Int32;
      names: Int32;
      typed: Int32;
      folded: Int32;
      first_quarter: Int32;
      last_quarter: Int32;
      declarations_latest: Int32;
      names_latest: Int32;
      policy_connect: Int32;
      funded: Int32;
      one_quarter: Int32;
      shared: Int32;
      records: Int32;
      pages: Int32;
    }>(
      `with ${DECLARATIONS},
latest as (select max(q) as q from d),
per_name as (
  select client_name, count(distinct q) as quarters, count(distinct registrant_id) as firms
  from d group by client_name
)
select count(*)::int as declarations,
  count(distinct (registrant_id, client_name))::int as pairs,
  count(distinct client_name)::int as names,
  count(distinct client_name_as_listed)::int as typed,
  count(distinct folded)::int as folded,
  min(d.q)::int as first_quarter, max(d.q)::int as last_quarter,
  (count(*) filter (where d.q = latest.q))::int as declarations_latest,
  (count(distinct client_name) filter (where d.q = latest.q))::int as names_latest,
  (count(distinct client_name) filter (where registrant_id = ${sqlText(POLICY_CONNECT.id)}))::int as policy_connect,
  count(funded_by)::int as funded,
  (select count(*) from per_name where quarters = 1)::int as one_quarter,
  (select count(*) from per_name where firms > 1)::int as shared,
  (select count(*) from ${TABLE.clients})::int as records,
  (select count(*) from ${TABLE.client_page_registrants})::int as pages
from d cross join latest`,
      "declarations",
    ),
    read<{
      declarations: Int32;
      files: Int32;
      first_quarter: Int32;
      last_quarter: Int32;
      fragments: Int32;
      in_fragments: Int32;
      no_page: Int32;
      no_page_firms: Int32;
      test: Utf8;
    }>(
      `with f as (
  select *, registrant_id in (
    select registrant_id from ${TABLE.registrants}
    where status = ${sqlText(NO_PAGE)} and registrant_id <> ${sqlText(TEST_ENTRY)}
  ) as no_page
  from ${TABLE.quarterly_file_clients}
)
select count(*)::int as declarations, count(distinct quarter_start)::int as files,
  min(${quarterSql()})::int as first_quarter, max(${quarterSql()})::int as last_quarter,
  (count(distinct quarter_start) filter (where partial_file))::int as fragments,
  (count(*) filter (where partial_file))::int as in_fragments,
  (count(*) filter (where no_page))::int as no_page,
  (count(distinct registrant_id) filter (where no_page))::int as no_page_firms,
  coalesce(max(name_in_file) filter (where registrant_id = ${sqlText(TEST_ENTRY)}), '') as test
from f`,
      "declarations in the quarterly files",
    ),
    read<{
      name: Utf8;
      declarations: Int32;
      firms: Int32;
      first_quarter: Int32;
      last_quarter: Int32;
      all_firms: Int32;
    }>(
      `with ${DECLARATIONS}
select client_name as name, count(*)::int as declarations, count(distinct registrant_id)::int as firms,
  min(q)::int as first_quarter, max(q)::int as last_quarter,
  (select count(distinct registrant_id) from d where folded = ${sqlText(EXAMPLE)})::int as all_firms
from d where folded = ${sqlText(EXAMPLE)}
group by client_name
order by declarations desc, name`,
      `client names that fold to '${EXAMPLE}'`,
    ),
    read<{ quarters: Int32; found: Int32; agreed: Int32 }>(
      `with u as (
  ${held(TABLE.return_clients, "1 as r, 0 as p, 0 as f")}
  union all ${held(TABLE.client_page_registrants, "0, 1, 0")}
  union all ${held(TABLE.quarterly_file_clients, "0, 0, 1")}
), k as (
  select registrant_id, quarter_start, client_name, max(r) + max(p) + max(f) as tables
  from u group by registrant_id, quarter_start, client_name
)
select count(distinct quarter_start)::int as quarters, count(*)::int as found,
  (count(*) filter (where tables = 3))::int as agreed
from k`,
      "declarations in the three client tables",
    ),
    read<{ year: Int32; funded: Int32 }>(
      `select year::int as year, count(funded_by)::int as funded
from ${TABLE.return_clients} group by year order by year`,
      "declarations by year",
    ),
  ]);
  const [c] = counts;
  const [f] = files;
  const [a] = agreement;
  if (c === undefined || f === undefined || a === undefined)
    throw new Error(`No declarations in ${TABLE.return_clients}`);

  const latest = formatQuarter(c.last_quarter);
  const rungs: readonly Count[] = [
    {
      id: "declarations",
      kind: "rung",
      name: "Declarations",
      gloss: "a client name on one firm’s return for one quarter",
      value: c.declarations,
      after: "",
      how: "One client name on one firm’s return for one quarter: a client a firm keeps for ten quarters counts ten times.",
    },
    {
      id: "pages",
      kind: "copy",
      name: "The clients’ own pages",
      gloss: "the same declarations on the clients’ own pages",
      value: c.pages,
      after: "",
      how: "The firms each client’s own page lists, quarter by quarter: the same declarations, seen from the client.",
    },
    {
      id: "files",
      kind: "copy",
      name: "The quarterly files",
      gloss: `and in the quarterly files, ${formatQuarters(f.first_quarter, f.last_quarter)}`,
      value: f.declarations,
      after: "",
      how: `The ${formatCount(f.files)} quarterly files the data holds, ${formatQuarters(f.first_quarter, f.last_quarter)}, ${inWords(f.fragments)} of them fragments: the same declarations again, with ${formatCount(f.no_page)} by ${plural(f.no_page_firms, "firm")} that have no page of their own.`,
    },
    {
      id: "pairs",
      kind: "rung",
      name: "Firm-and-client pairs",
      gloss: "a firm and a client name, however many quarters",
      value: c.pairs,
      after: "",
      how: "A firm and a client name it declared at least once: a name on two firms’ returns is two pairs.",
    },
    {
      id: "names",
      kind: "rung",
      name: "Client names",
      gloss: "a name as typed, case and spacing aside, whichever firm declared it",
      value: c.names,
      after: "",
      how: "Each client name once, whichever firm declared it and however often; spellings that differ only in case or spacing are already one name.",
    },
    {
      id: "folded",
      kind: "rung",
      name: "Names with spellings folded",
      gloss: "also ignoring accents, punctuation, ‘The’ and legal forms such as Ltd and plc",
      value: c.folded,
      after: `only ${formatCount(c.names - c.folded)} fewer`,
      how: "Client names that differ only in accents, punctuation, ‘The’ or a legal form such as Ltd or plc count once.",
    },
    {
      id: "latest",
      kind: "rung",
      name: `Names in the latest quarter, ${latest}`,
      gloss: `on ${formatCount(c.declarations_latest)} declarations`,
      value: c.names_latest,
      after: "",
      how: `Each client name once on the returns for ${latest}, which hold ${formatCount(c.declarations_latest)} declarations.`,
    },
    {
      id: "organisations",
      kind: "none",
      name: "Organisations",
      gloss: "cannot be counted, a client has no identifier",
      value: c.declarations,
      after: "",
      how: "A client is a name as typed, with no identifier: no count can say that two names are one body, or that one name is two.",
    },
  ];
  const counted = rungs.filter((r) => r.kind === "rung").map((r) => r.value);
  const [early, late] = [
    funded.filter((y) => y.year < FUNDED.before).map((y) => y.funded),
    funded.filter((y) => y.year >= FUNDED.since).map((y) => y.funded),
  ];

  return {
    counts: rungs,
    high: Math.max(...counted),
    low: Math.min(...counted),
    first: c.first_quarter,
    last: c.last_quarter,
    example: {
      spellings: spellings.map((s) => ({
        name: s.name,
        declarations: s.declarations,
        firms: s.firms,
        first: s.first_quarter,
        last: s.last_quarter,
      })),
      declarations: spellings.reduce((n, s) => n + s.declarations, 0),
      firms: spellings[0]?.all_firms ?? 0,
      first: Math.min(...spellings.map((s) => s.first_quarter)),
      last: Math.max(...spellings.map((s) => s.last_quarter)),
    },
    added: c.declarations + c.pages + f.declarations,
    files: {
      fragments: f.fragments,
      inFragments: f.in_fragments,
      noPageFirms: f.no_page_firms,
      test: f.test,
    },
    agreement: a,
    names: c.names,
    typed: c.typed,
    shared: c.shared,
    oneQuarter: c.one_quarter,
    policyConnect: c.policy_connect,
    records: c.records,
    funded: {
      declarations: c.funded,
      of: c.declarations,
      early: { before: FUNDED.before, low: Math.min(...early), high: Math.max(...early) },
      late: { since: FUNDED.since, low: Math.min(...late), high: Math.max(...late) },
    },
  };
});

/** How many times smaller than the declarations a count is, always to one decimal: "4.6", "24.0". */
export const timesSmaller = (count: Count, declarations: number): string =>
  (declarations / count.value).toFixed(1);
/** The span of an example or a spelling: "2015 Q1 to 2026 Q3". */
export const span = (s: { readonly first: number; readonly last: number }): string =>
  formatQuarters(s.first, s.last);
