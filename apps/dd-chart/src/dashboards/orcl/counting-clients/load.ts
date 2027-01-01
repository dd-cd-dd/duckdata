import type { Int32, Utf8 } from "apache-arrow";
import { COLOUR, RCL, foldedNameSql, once, quarterSql, read, sqlText } from "../data";
import {
  formatCount,
  formatPercent,
  formatQuarter,
  formatQuarters,
  inWords,
  plural,
} from "../format";
import type { TipRow } from "../TipRows.svelte";

// What "a client" counts: the declarations on the returns counted five ways, the same declarations
// as two other tables hold them, and one company's spellings up close. A client has no identifier,
// so none of the counts is of organisations.

/** The folded name (`foldedNameSql`) whose spellings the second panel shows. */
const EXAMPLE = "pfizer";

/** One bar and its words. */
export interface Bar {
  readonly name: string;
  /** Beside the name: how it is counted. */
  readonly gloss?: string;
  /** Left out for what cannot be counted, which is drawn as an empty track. */
  readonly value?: number;
  /** A few words beside the value. */
  readonly after?: string;
  /** The declarations of the first bar as another table holds them: thin and grey. */
  readonly copy?: true;
  readonly tip: readonly TipRow[];
}

/** One client name that folds to the example's, or all of them together. */
interface Spelling {
  readonly name: string;
  readonly declarations: number;
  readonly firms: number;
  /** The quarters of its first and last declaration. */
  readonly first: number;
  readonly last: number;
}

/** How many times smaller than the declarations a count is: "4.6". */
export const timesSmaller = (value: number, declarations: number): string =>
  (declarations / value).toFixed(1);

export const loadCounting = once(async () => {
  const [[c], [copies], [all, ...spellings]] = await Promise.all([
    read<{
      declarations: Int32;
      pairs: Int32;
      names: Int32;
      folded: Int32;
      first: Int32;
      last: Int32;
      declarationsLatest: Int32;
      namesLatest: Int32;
    }>(
      `select count(*)::int as declarations,
  count(distinct (registrant_id, client_name))::int as pairs,
  count(distinct client_name)::int as names,
  count(distinct ${foldedNameSql("client_name")})::int as folded,
  min(q) as first, max(q) as last,
  (count(*) filter (where q = latest))::int as "declarationsLatest",
  (count(distinct client_name) filter (where q = latest))::int as "namesLatest"
from (
  select registrant_id, client_name, ${quarterSql()} as q, max(q) over () as latest
  from ${RCL}.return_clients
)`,
      "declarations",
    ),
    read<{
      pages: Int32;
      inFiles: Int32;
      files: Int32;
      fragments: Int32;
      first: Int32;
      last: Int32;
    }>(
      `select (select count(*) from ${RCL}.client_page_registrants)::int as pages,
  count(*)::int as "inFiles", count(distinct quarter_start)::int as files,
  (count(distinct quarter_start) filter (where partial_file))::int as fragments,
  min(${quarterSql()}) as first, max(${quarterSql()}) as last
from ${RCL}.quarterly_file_clients`,
      "declarations in the quarterly files",
    ),
    // The rollup's row for all the spellings comes first: a firm can use several, so theirs do not add up.
    read<{ name: Utf8; declarations: Int32; firms: Int32; first: Int32; last: Int32 }>(
      `select coalesce(client_name, '') as name, count(*)::int as declarations,
  count(distinct registrant_id)::int as firms, min(${quarterSql()}) as first, max(${quarterSql()}) as last
from ${RCL}.return_clients
where ${foldedNameSql("client_name")} = ${sqlText(EXAMPLE)}
group by rollup (client_name)
order by grouping(client_name) desc, declarations desc, name`,
      `client names that fold to '${EXAMPLE}'`,
    ),
  ]);
  if (c === undefined || copies === undefined || all === undefined)
    throw new Error(`No declarations in ${RCL}`);

  const count = (value: number, colour: string = COLOUR.named): TipRow => ({
    label: "Count",
    value: formatCount(value),
    colour,
  });
  const smaller = (value: number): TipRow => ({
    label: "Times smaller than declarations",
    value: timesSmaller(value, c.declarations),
  });
  const counts: readonly Bar[] = [
    {
      name: "Declarations",
      gloss: "a client name on one firm’s return for one quarter",
      value: c.declarations,
      tip: [
        count(c.declarations),
        { label: "A client a firm keeps for ten quarters counts ten times." },
      ],
    },
    {
      name: "On the clients’ own pages",
      gloss: "nearly the same declarations, not to be added",
      value: copies.pages,
      copy: true,
      tip: [
        count(copies.pages, COLOUR.context),
        { label: "The firms each client’s page lists, quarter by quarter." },
      ],
    },
    {
      name: `In ${formatCount(copies.files)} quarterly files`,
      gloss: `nearly the same again, ${formatQuarters(copies.first, copies.last)}`,
      value: copies.inFiles,
      copy: true,
      tip: [
        count(copies.inFiles, COLOUR.context),
        { label: `Files that are only fragments: ${inWords(copies.fragments)}.` },
      ],
    },
    {
      name: "Firm-and-client pairs",
      gloss: "a firm and a client name, however many quarters",
      value: c.pairs,
      tip: [count(c.pairs), smaller(c.pairs)],
    },
    {
      name: "Client names",
      gloss: "a name as typed, case and spacing aside, whichever firm declared it",
      value: c.names,
      tip: [count(c.names), smaller(c.names)],
    },
    {
      name: "Names with spellings folded",
      gloss: "also ignoring accents, punctuation, ‘The’ and legal forms such as Ltd and plc",
      value: c.folded,
      after: `${formatCount(c.names - c.folded)} fewer`,
      tip: [
        count(c.folded),
        smaller(c.folded),
        { label: "Fewer than client names", value: formatPercent(1 - c.folded / c.names) },
      ],
    },
    {
      name: `Names in the latest quarter, ${formatQuarter(c.last)}`,
      gloss: `on ${plural(c.declarationsLatest, "declaration")}`,
      value: c.namesLatest,
      tip: [count(c.namesLatest), smaller(c.namesLatest)],
    },
    {
      name: "Organisations",
      gloss: "cannot be counted, a client has no identifier",
      tip: [{ label: "Two names can be one body, and one name can be two." }],
    },
  ];
  return { ...c, counts, example: { all, spellings } };
});
export type Counting = Awaited<ReturnType<typeof loadCounting>>;

/** Which firms and quarters a spelling is from: "5 firms, 2015 Q1 to 2026 Q3". */
export const source = (s: Spelling): string =>
  `${plural(s.firms, "firm")}, ${formatQuarters(s.first, s.last)}`;
