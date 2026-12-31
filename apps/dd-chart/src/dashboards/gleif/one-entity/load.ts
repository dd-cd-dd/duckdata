import type { Int32, Utf8 } from "apache-arrow";
import { fetched, query } from "../../../access";
import { TABLE, once } from "../data";
import {
  ABOUT_NAMES,
  TIES,
  TIE_NAMES,
  aboutSql,
  type About,
  type Statement,
  type Tie,
} from "./branches";
import { CODES, CURRENT } from "./words";

// What an entity's tree is read from. Its own rows are a few in each table, and the tables are sorted
// by LEI, so they are read where they lie. Its ties are found by the parent too, so four columns of
// the relationships are read whole: 5 MB, which other charts of the page read as well. Every legal
// name is 75 MB with its LEI, so names are read whole only for a search or a long list.

/** The entity at the other end of a tie. */
export interface Link {
  readonly lei: string;
  /** The IRI of the relationship's status; a successor has none, "". */
  readonly status: string;
}

export interface Ties {
  /** A tie the entity does not have is not in it. */
  readonly links: ReadonlyMap<Tie, readonly Link[]>;
  /** Successors without an LEI, which are given by name. */
  readonly successorNames: readonly string[];
}

/** What an entity says of itself; a branch without a statement is not in it. */
export type Says = ReadonlyMap<About, readonly Statement[]>;

/** What the line of an entity says of it. */
export interface Related {
  readonly lei: string;
  /** "" where the entity is not in the register, though another names it. */
  readonly name: string;
  /** IRIs, "" where not stated. */
  readonly jurisdiction: string;
  readonly registration: string;
}

/**
 * Eighteen capitals or digits and two check digits, so not a word of twenty letters: what may be
 * written into a query as an LEI.
 */
export const isLei = (text: string): boolean => /^[A-Z0-9]{18}[0-9]{2}$/.test(text);
const checked = (lei: string): string => {
  if (!isLei(lei)) throw new Error(`${lei} is not an LEI`);
  return lei;
};

const readCodes = once(async () => {
  const rows = await fetched<{ term: Utf8; name: Utf8 }>(`
select 'region:' || jurisdiction_code as term, name from ${TABLE.jurisdictions}
union all
select 'elf:' || legal_form_code, name from ${TABLE.legal_forms}
where name_no = 1 and name is not null
union all
select 'authority:' || registration_authority_code, name from ${TABLE.registration_authorities}
where name is not null`);
  for (const { term, name } of rows) CODES.set(term, name);
});

export async function readAbout(lei: string): Promise<Says> {
  const [rows] = await Promise.all([
    query<{ branch: Utf8; s: Utf8; p: Utf8; o: Utf8 }>(aboutSql(checked(lei))),
    readCodes(),
  ]);
  if (rows.length === 0) throw new Error(`${lei} is not in the register`);
  return new Map(
    ABOUT_NAMES.map((name) => [name, rows.filter(({ branch }) => branch === name)] as const).filter(
      ([, statements]) => statements.length > 0,
    ),
  );
}

export async function readTies(lei: string): Promise<Ties> {
  checked(lei);
  const [relationships, successors] = await Promise.all([
    fetched<{ child: Utf8; parent: Utf8; suffix: Utf8; status: Utf8 }>(`
select child_lei as child, parent_lei as parent, relationship_suffix as suffix,
  relationship_status_iri as status
from ${TABLE.relationships}
where child_lei = '${lei}' or parent_lei = '${lei}'`),
    query<{ child: Utf8; parent: Utf8; name: Utf8 }>(`
select lei as child, coalesce(successor_lei, '') as parent, coalesce(successor_name, '') as name
from ${TABLE.successors}
where lei = '${lei}' or successor_lei = '${lei}'
-- A few entities give the same successor twice.
group by all
order by min(successor_no)`),
  ]);
  const rows = [
    ...relationships,
    ...successors.filter((r) => r.parent !== "").map((r) => ({ ...r, suffix: "", status: "" })),
  ];
  return {
    links: new Map(
      TIE_NAMES.map((tie) => {
        const { suffix, up } = TIES[tie];
        const links = rows
          .filter((r) => r.suffix === suffix && (up ? r.child : r.parent) === lei)
          .map((r) => ({ lei: up ? r.parent : r.child, status: r.status }));
        return [tie, links] as const;
      }).filter(([, links]) => links.length > 0),
    ),
    successorNames: [
      ...new Set(successors.filter((r) => r.child === lei && r.name !== "").map((r) => r.name)),
    ],
  };
}

/** The most entities whose names are looked up where they lie; for more, every name is read. */
export const FEW = 25;
/** Whether every legal name is in memory: from the first search or the first long list on. */
let whole = false;
export const haveNames = (): boolean => whole;

/** The lines of the entities given; one that is not in the register has no name. */
export async function readRelated(leis: readonly string[]): Promise<readonly Related[]> {
  if (leis.length === 0) return [];
  const rows = await (whole || leis.length > FEW ? fetched : query)<{
    lei: Utf8;
    name: Utf8;
    jurisdiction: Utf8;
    registration: Utf8;
  }>(`
select lei, legal_name as name, coalesce(legal_jurisdiction_iri, '') as jurisdiction,
  registration_status_iri as registration
from ${TABLE.entities}
where lei in (${leis.map((lei) => `'${checked(lei)}'`).join(", ")})`);
  whole ||= leis.length > FEW;
  const found = new Map(rows.map((row) => [row.lei, row]));
  return leis.map((lei) => found.get(lei) ?? { lei, name: "", jurisdiction: "", registration: "" });
}

/** An entity that a search found. */
export interface Hit extends Related {
  /** The other name that matched better than the legal one, and its kind: "" where none did. */
  readonly other: string;
  readonly kind: string;
}
export interface Hits {
  readonly text: string;
  readonly total: number;
  /** The best `SHOWN`. */
  readonly hits: readonly Hit[];
}
export const SHOWN = 20;

/**
 * The entities with `text` in their legal name or another, case and accents aside: exact first, then
 * names that start with it, then those with a word that does, then the rest. Among equals, those
 * with a current LEI, then those with the most entities tied under them, then the shortest names. A
 * whole LEI is looked up as one, and needs no names.
 */
export async function search(text: string): Promise<Hits> {
  if (isLei(text.toUpperCase())) {
    const found = (await readRelated([text.toUpperCase()])).filter((r) => r.name !== "");
    return { text, total: found.length, hits: found.map((r) => ({ ...r, other: "", kind: "" })) };
  }
  // A no-break or an ideographic space in a name is a space like any other: by replace, as translate
  // takes as long as the rest of the search.
  const fold = (sql: string): string =>
    `lower(strip_accents(replace(replace(${sql}, '\u00a0', ' '), '\u3000', ' ')))`;
  /** Words alone, one space apart, so "Apple Inc." is exactly "apple inc". */
  const words = (sql: string): string =>
    `trim(regexp_replace(${sql}, '[^\\p{L}\\p{N}]+', ' ', 'g'))`;
  // `contains` and not `like`, so that % and _ are characters like any other.
  // In capitals, as `fetched` takes a lower-case "lake.co.uk" for a table; `fold` undoes it.
  const wanted = fold(
    `'${text.replaceAll("'", "''").replaceAll(/[a-z]/g, (letter) => letter.toUpperCase())}'`,
  );
  // An entity is listed by its best name, and of equals by the legal one, whose `kind` is "".
  const rows = await fetched<{
    lei: Utf8;
    name: Utf8;
    jurisdiction: Utf8;
    registration: Utf8;
    other: Utf8;
    kind: Utf8;
    total: Int32;
  }>(`
with named as (
  select lei, '' as kind, legal_name as name, ${fold("legal_name")} as folded from ${TABLE.entities}
  union all
  select lei, name_type, name, ${fold("name")} from ${TABLE.names}
), found as (
  select lei, case
      when ${words("folded")} = ${words(wanted)} then 0
      when starts_with(folded, ${wanted}) then 1
      when contains(' ' || ${words("folded")}, ' ' || ${words(wanted)}) then 2
      else 3 end as rank,
    if(kind = '', '', name) as other, kind
  from named
  where contains(folded, ${wanted})
  qualify row_number() over (partition by lei order by rank, kind <> '', length(name)) = 1
), under as (
  select parent_lei, count(distinct child_lei) as entities
  from ${TABLE.relationships}
  where child_lei <> parent_lei
  group by parent_lei
)
select f.lei, e.legal_name as name, coalesce(e.legal_jurisdiction_iri, '') as jurisdiction,
  e.registration_status_iri as registration, f.other, f.kind, (count(*) over ())::int as total
from found as f
join ${TABLE.entities} as e on e.lei = f.lei
left join under as u on u.parent_lei = f.lei
order by f.rank, regexp_matches(registration, '${CURRENT.source}') desc,
  coalesce(u.entities, 0) desc, length(e.legal_name), e.legal_name, f.lei
limit ${String(SHOWN)}`);
  whole = true;
  return { text, total: rows[0]?.total ?? 0, hits: rows };
}
