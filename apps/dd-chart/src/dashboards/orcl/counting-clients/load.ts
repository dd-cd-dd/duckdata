import type { Bool, Int32, Utf8 } from "apache-arrow";
import { POLICY_CONNECT, RCL, TABLE, daySql, quarterSql, read, sqlText } from "../data";
import { formatCount, formatPercent, formatQuarter, formatQuarters, plural } from "../format";

// How many clients the register has, counted every way a reader might: by row, by pair of firm and
// name, by name; by spelling, down to two foldings written here; and by the period looked at. The
// register gives a client no identifier, so none of them counts organisations.

/** The words the second folding drops: legal forms and the article. */
const DROPPED = [
  "limited",
  "ltd",
  "plc",
  "llp",
  "lp",
  "inc",
  "incorporated",
  "corporation",
  "corp",
  "company",
  "the",
] as const;
/** SQL for `text` between spaces without the `words`, wherever they stand. They are dropped twice
 * because two in a row ("corp ltd") share the space between them, and one pass sees only the first. */
const without = (text: string, words: readonly string[]): string => {
  const drop = `' (${words.join("|")}) '`;
  return `trim(regexp_replace(regexp_replace(' ' || ${text} || ' ', ${drop}, ' ', 'g'), ${drop}, ' ', 'g'))`;
};
/**
 * Every client row with the keys of its name, as CTEs. None is a column of the lake. `punct` is the
 * name in lower case without accents (strip_accents leaves 'ø', which is read as 'o'), with '&' read
 * as 'and', apostrophes dropped and every run of other characters that are not letters or digits
 * read as one space. `legal` drops the words of `DROPPED` from that as well, and `article` only the
 * 'the' among them: what that one word folds, which is no legal form.
 */
const FOLDED = `nm as (
  select client_name, trim(regexp_replace(replace(replace(replace(replace(lower(strip_accents(client_name)), 'ø', 'o'), '&', ' and '), '’', ''), '''', ''), '[^\\p{L}\\p{N}]+', ' ', 'g')) as punct
  from (select distinct client_name from ${TABLE.return_clients})
), k as (
  select client_name, punct, ${without("punct", DROPPED)} as legal, ${without("punct", ["the"])} as article
  from nm
), rc as (
  select c.registrant_id, c.quarter_start, c.year, c.quarter, c.return_no, c.client_name, c.client_name_as_listed, c.client_id, k.punct, k.legal, k.article
  from ${TABLE.return_clients} as c inner join k using (client_name)
)`;
/** Parts the spellings of one name in a single text column: no name holds it. */
const UNIT_SEPARATOR = "\u001f";

/**
 * Two names of one client that no folding of spelling joins, for the note: it quotes them only
 * while both are on a return and still have two keys.
 */
const RENAMED = ["APPG on Hydrogen", "All Party Parliamentary Group on Hydrogen"] as const;

/** The names shown one at a time beside the ladder, by their `legal` key. */
export const EXAMPLES = {
  pfizer: "Pfizer",
  "edf energy": "EDF Energy",
  tipa: "TIPA",
} as const;
export type ExampleKey = keyof typeof EXAMPLES;
const EXAMPLE_KEYS: readonly ExampleKey[] = ["pfizer", "edf energy", "tipa"];

/** One `client_name` that shares a folded key with another. */
export interface Spelling {
  /** As the lake keeps it: case and spacing folded, nothing else. */
  readonly name: string;
  /** Its key once punctuation is folded. */
  readonly punct: string;
  readonly rows: number;
  readonly firms: number;
  readonly quarters: number;
  /** year × 4 + quarter − 1, of its first and last row. */
  readonly first: number;
  readonly last: number;
  /** Whether the register's own client list has a record under this name. */
  readonly record: boolean;
}
/** The names that the two foldings together read as one. */
export interface Fold {
  /** The key they share once legal forms are dropped. */
  readonly key: string;
  /** Most rows first. */
  readonly names: readonly Spelling[];
  /** Of all its names together; firms and quarters are distinct, so not the sums of the names'. */
  readonly rows: number;
  readonly firms: number;
  readonly quarters: number;
}
/** Names that one step of folding made one, with the client rows they have between them. */
export interface Merge {
  readonly names: readonly string[];
  readonly rows: number;
}

/** `names`: the count of `client_name`, the same bar in every group; `ours`: a folding of this chart. */
export type Kind = "names" | "other" | "ours";
export interface Rung {
  readonly id: string;
  readonly label: string;
  /** A few words under or beside the label; "" for none. */
  readonly mark: string;
  readonly value: number;
  readonly kind: Kind;
  /** What exactly is counted, for the tooltip. */
  readonly says: string;
  /** How many fewer than the rung above, where both count the same thing; 0 on the rest. */
  readonly fewer: number;
  /** The rung above, as the end of "190 fewer than …"; "" where `fewer` is 0. */
  readonly than: string;
  /** What the step from the rung above took away, written between the two bars: the longest wording first; none where nothing is written. */
  readonly note: readonly string[];
  /** The largest merges of that step, by client rows; none where the step folds nothing. */
  readonly merges: readonly Merge[];
}
export interface Ladder {
  readonly id: "unit" | "spelling" | "period";
  readonly title: string;
  /** What its axis counts. */
  readonly axis: string;
  /** The end of its axis. */
  readonly max: number;
  readonly rungs: readonly Rung[];
}

export interface Counting {
  readonly ladders: readonly Ladder[];
  readonly examples: Readonly<Record<ExampleKey, Fold>>;
  /** Every group of names with a shared key, by key. */
  readonly folds: readonly Fold[];
  /** The names in them. */
  readonly shared: number;
  /** The most names any one of them has. */
  readonly largest: number;
  readonly rows: number;
  readonly pairs: number;
  readonly names: number;
  /** The first and the last quarter with returns, and the names on the last one's returns. */
  readonly first: number;
  readonly last: number;
  readonly namesLast: number;
  /** The quarters between the two that no return is for. */
  readonly missing: readonly number[];
  /** The earliest day a profile gives for a firm's leaving: firms that left before it have no profile. */
  readonly earliestCeased: number;
  /** Names that appear in one quarter only, and those Policy Connect lists. */
  readonly oneQuarter: number;
  readonly policyConnect: number;
  /** Two names of one client that the foldings leave apart; none if either has gone or they now fold together. */
  readonly renamed: readonly string[];
}

/** An axis end just above `value`: 31,275 gives 32,000 and 6,966 gives 7,000. */
function axisEnd(value: number): number {
  const unit = 10 ** Math.floor(Math.log10(value)) / 10;
  return Math.ceil((value * 1.001) / unit) * unit;
}
const top = (merges: readonly Merge[]): readonly Merge[] =>
  merges.toSorted((a, b) => b.rows - a.rows).slice(0, 3);
/** The rows under each key, keys and rows in the order met. */
function grouped<T>(rows: readonly T[], key: (row: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const row of rows) groups.set(key(row), [...(groups.get(key(row)) ?? []), row]);
  return groups;
}
const sum = (numbers: readonly number[]): number => numbers.reduce((a, b) => a + b, 0);

export async function loadCounting(): Promise<Counting> {
  const [counts, shared, respelt, held] = await Promise.all([
    read<{
      client_rows: Int32;
      returns: Int32;
      firms: Int32;
      pairs: Int32;
      typed: Int32;
      names: Int32;
      punct_keys: Int32;
      legal_keys: Int32;
      article_keys: Int32;
      no_record: Int32;
      full_year: Int32;
      names_year: Int32;
      names_last: Int32;
      legal_last: Int32;
      rows_last: Int32;
      policy_connect: Int32;
      one_quarter: Int32;
      one_firm: Int32;
      records: Int32;
      record_names: Int32;
      renamed_keys: Int32;
      earliest_ceased: Int32;
    }>(
      `with ${FOLDED},
span as (
  select max(quarter_start) as last_start,
    (select max(year) from (select year from rc group by year having count(distinct quarter) = 4)) as full_year
  from rc
), per_name as (
  select client_name, count(distinct quarter_start) as quarters, count(distinct registrant_id) as firms
  from rc group by client_name
)
select count(*)::int as client_rows,
  count(distinct (registrant_id, quarter_start, return_no))::int as returns,
  count(distinct registrant_id)::int as firms,
  count(distinct (registrant_id, client_name))::int as pairs,
  count(distinct client_name_as_listed)::int as typed,
  count(distinct client_name)::int as names,
  count(distinct punct)::int as punct_keys,
  count(distinct legal)::int as legal_keys,
  count(distinct article)::int as article_keys,
  count(distinct client_name) filter (where client_id is null)::int as no_record,
  any_value(full_year)::int as full_year,
  count(distinct client_name) filter (where year = full_year)::int as names_year,
  count(distinct client_name) filter (where quarter_start = last_start)::int as names_last,
  count(distinct legal) filter (where quarter_start = last_start)::int as legal_last,
  count(*) filter (where quarter_start = last_start)::int as rows_last,
  count(distinct client_name) filter (where registrant_id = '${POLICY_CONNECT.id}')::int as policy_connect,
  (select count(*) filter (where quarters = 1) from per_name)::int as one_quarter,
  (select count(*) filter (where firms = 1) from per_name)::int as one_firm,
  (select count(*) from ${TABLE.clients})::int as records,
  (select count(distinct client_name) from ${TABLE.clients})::int as record_names,
  count(distinct legal) filter (where client_name in (${RENAMED.map(sqlText).join(", ")}))::int as renamed_keys,
  (select ${daySql("min(ceased_on)")} from ${TABLE.registrants})::int as earliest_ceased
from rc cross join span`,
      "client rows",
    ),
    read<{
      legal: Utf8;
      punct: Utf8;
      client_name: Utf8;
      client_rows: Int32;
      firms: Int32;
      quarters: Int32;
      first_quarter: Int32;
      last_quarter: Int32;
      has_record: Bool;
      group_rows: Int32;
      group_firms: Int32;
      group_quarters: Int32;
    }>(
      `with ${FOLDED},
g as (
  select legal, count(*)::int as group_rows, count(distinct registrant_id)::int as group_firms,
    count(distinct quarter_start)::int as group_quarters
  from rc group by legal having count(distinct client_name) > 1
)
select legal, punct, client_name, count(*)::int as client_rows, count(distinct registrant_id)::int as firms,
  count(distinct quarter_start)::int as quarters,
  min(${quarterSql()})::int as first_quarter, max(${quarterSql()})::int as last_quarter,
  bool_or(client_id is not null) as has_record,
  any_value(group_rows)::int as group_rows, any_value(group_firms)::int as group_firms,
  any_value(group_quarters)::int as group_quarters
from rc inner join g using (legal)
group by legal, punct, client_name
order by legal, client_rows desc, client_name`,
      "names that share a folded key",
    ),
    read<{ client_name: Utf8; typed: Utf8; client_rows: Int32 }>(
      `select client_name, count(*)::int as client_rows,
  string_agg(distinct client_name_as_listed, '${UNIT_SEPARATOR}' order by client_name_as_listed) as typed
from ${TABLE.return_clients}
group by client_name having count(distinct client_name_as_listed) > 1
order by client_rows desc, client_name
limit 3`,
      "names typed more than one way",
    ),
    read<{ quarter: Int32 }>(
      `select distinct ${quarterSql()} as quarter from ${TABLE.return_clients} order by quarter`,
      "quarters with client rows",
    ),
  ]);
  const [c] = counts;
  const quarters = held.map((r) => r.quarter);
  const [first, last] = [quarters[0], quarters.at(-1)];
  if (c === undefined || first === undefined || last === undefined)
    throw new Error(`No client rows in ${RCL}`);
  const missing = Array.from({ length: last - first + 1 }, (_, i) => first + i).filter(
    (q) => !quarters.includes(q),
  );

  const folds = [...grouped(shared, (r) => r.legal)].map(([key, rows]): Fold => ({
    key,
    names: rows.map((r) => ({
      name: r.client_name,
      punct: r.punct,
      rows: r.client_rows,
      firms: r.firms,
      quarters: r.quarters,
      first: r.first_quarter,
      last: r.last_quarter,
      record: r.has_record,
    })),
    rows: rows[0]?.group_rows ?? 0,
    firms: rows[0]?.group_firms ?? 0,
    quarters: rows[0]?.group_quarters ?? 0,
  }));
  const byKey = new Map(folds.map((f) => [f.key, f]));
  const example = (key: ExampleKey): Fold => {
    const fold = byKey.get(key);
    if (fold === undefined) throw new Error(`No names fold to '${key}' in ${TABLE.return_clients}`);
    return fold;
  };
  // Names that differ in punctuation alone share a `punct`; a fold whose names have more than one
  // `punct` is one the legal forms made, and it joined one name of each `punct`: the one with most
  // rows stands for the others, which the step before had already joined to it.
  const byPunctuation = top(
    [...grouped(shared, (r) => r.punct).values()]
      .filter((rows) => rows.length > 1)
      .map((rows) => ({
        names: rows.map((r) => r.client_name),
        rows: sum(rows.map((r) => r.client_rows)),
      })),
  );
  const byLegalForm = top(
    folds
      .filter((f) => new Set(f.names.map((n) => n.punct)).size > 1)
      .map((f) => ({
        names: [...grouped(f.names, (n) => n.punct).values()].flatMap((names) =>
          names.slice(0, 1).map((n) => n.name),
        ),
        rows: f.rows,
      })),
  );
  const byCase = respelt.map((r) => ({
    names: r.typed.split(UNIT_SEPARATOR),
    rows: r.client_rows,
  }));

  const whole = formatQuarters(first, last);
  const gap =
    missing.length === 0
      ? ""
      : `: ${plural(quarters.length, "quarter")}, as no profile shows ${missing.map(formatQuarter).join(" or ")}`;
  const names = {
    value: c.names,
    kind: "names",
    fewer: 0,
    than: "",
    note: [],
    merges: [],
  } as const satisfies Partial<Rung>;
  const other = { ...names, kind: "other" } as const satisfies Partial<Rung>;
  const nameAxis = axisEnd(c.typed);
  const ladders: readonly Ladder[] = [
    {
      id: "unit",
      title: "What is counted",
      axis: "rows, pairs or names",
      max: axisEnd(c.client_rows),
      rungs: [
        {
          ...other,
          id: "rows",
          label: "Client rows",
          mark: "",
          value: c.client_rows,
          says: `One name on one firm’s return for one quarter: ${formatCount(c.returns)} returns of ${plural(c.firms, "firm")}, ${whole}. A client a firm keeps for ten quarters is ten rows.`,
        },
        {
          ...other,
          id: "pairs",
          label: "Pairs of firm and name",
          mark: "",
          value: c.pairs,
          says: `A firm and a name it listed at least once: ${(c.client_rows / c.pairs).toFixed(1)} rows a pair on average. A name that two firms list is two pairs.`,
        },
        {
          ...names,
          id: "names",
          label: "Names",
          mark: "",
          says: `Distinct values of client_name, whoever listed them and however often. ${formatCount(c.one_firm)} of them (${formatPercent(c.one_firm / c.names)}) are listed by one firm only.`,
        },
      ],
    },
    {
      id: "spelling",
      title: "How it is spelt",
      axis: "distinct names",
      max: nameAxis,
      rungs: [
        {
          ...other,
          id: "typed",
          label: "Spellings as typed",
          mark: "",
          value: c.typed,
          says: "Distinct values of client_name_as_listed: the name exactly as the firm typed it.",
        },
        {
          ...names,
          id: "kept",
          label: "Names",
          mark: "as the lake keeps them",
          says: `Distinct values of client_name: the lake folds case and spacing and nothing that takes judgement. ${formatCount(c.no_record)} of them match no record in the register’s own list of clients, which has ${formatCount(c.records)} records under ${formatCount(c.record_names)} names.`,
          fewer: c.typed - c.names,
          than: "spellings as typed",
          note: [
            `${formatCount(c.typed - c.names)} fewer: case and spacing, folded by the lake`,
            `${formatCount(c.typed - c.names)} fewer: case and spacing`,
          ],
          merges: byCase,
        },
        {
          ...names,
          id: "punct",
          label: "Punctuation folded",
          mark: "our folding, not a lake key",
          value: c.punct_keys,
          kind: "ours",
          says: "The names in lower case without accents, with ‘&’ read as ‘and’, apostrophes dropped and every other character that is not a letter or a digit read as a space.",
          fewer: c.names - c.punct_keys,
          than: "names",
          note: [
            `${formatCount(c.names - c.punct_keys)} fewer: punctuation, accents and &`,
            `${formatCount(c.names - c.punct_keys)} fewer: punctuation`,
          ],
          merges: byPunctuation,
        },
        {
          ...names,
          id: "legal",
          label: "Legal form and ‘The’ folded",
          mark: "our folding, not a lake key",
          value: c.legal_keys,
          kind: "ours",
          says: `The same with these words dropped as well: Limited, Ltd, plc, LLP, LP, Inc, Incorporated, Corporation, Corp, Company and the article The, which is no legal form and alone makes ${formatCount(c.punct_keys - c.article_keys)} fewer. It can join two bodies that are not one.`,
          fewer: c.punct_keys - c.legal_keys,
          than: "with punctuation folded",
          note: [
            `${formatCount(c.punct_keys - c.legal_keys)} fewer: Limited, Ltd, plc, Inc, The`,
            `${formatCount(c.punct_keys - c.legal_keys)} fewer: Ltd, plc, The`,
          ],
          merges: byLegalForm,
        },
      ],
    },
    {
      id: "period",
      title: "Over what period",
      axis: "distinct names",
      max: nameAxis,
      rungs: [
        {
          ...names,
          id: "ever",
          label: `All ${String(quarters.length)} quarters`,
          mark: "",
          says: `Names on any return for ${whole}${gap}. ${formatCount(c.one_quarter)} of them (${formatPercent(c.one_quarter / c.names)}) appear in one quarter only.`,
        },
        {
          ...other,
          id: "year",
          label: `The year ${String(c.full_year)}`,
          mark: "",
          value: c.names_year,
          says: `Names on a return for any of the four quarters of ${String(c.full_year)}, the last whole year.`,
          fewer: c.names - c.names_year,
          than: `in all ${String(quarters.length)} quarters`,
        },
        {
          ...other,
          id: "quarter",
          label: `${formatQuarter(last)} alone`,
          mark: "",
          value: c.names_last,
          says: `Names on a return for ${formatQuarter(last)}, the latest quarter, from ${formatCount(c.rows_last)} client rows. With legal forms and ‘The’ folded they are ${formatCount(c.legal_last)}.`,
          fewer: c.names_year - c.names_last,
          than: `in ${String(c.full_year)}`,
        },
      ],
    },
  ];

  return {
    ladders,
    examples: {
      pfizer: example("pfizer"),
      "edf energy": example("edf energy"),
      tipa: example("tipa"),
    },
    folds,
    shared: shared.length,
    largest: Math.max(...folds.map((f) => f.names.length)),
    rows: c.client_rows,
    pairs: c.pairs,
    names: c.names,
    first,
    last,
    namesLast: c.names_last,
    missing,
    earliestCeased: c.earliest_ceased,
    oneQuarter: c.one_quarter,
    policyConnect: c.policy_connect,
    renamed: c.renamed_keys === RENAMED.length ? RENAMED : [],
  };
}

/** The options of the example picker, in the order shown. */
export const EXAMPLE_OPTIONS: readonly { readonly value: ExampleKey; readonly label: string }[] =
  EXAMPLE_KEYS.map((value) => ({ value, label: EXAMPLES[value] }));

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
/** A small count in words, as a sentence wants it: "four". */
export const inWords = (n: number): string => NUMBERS[n] ?? formatCount(n);
