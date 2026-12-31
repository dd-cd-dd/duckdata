import type { Int32, Utf8 } from "apache-arrow";
import { TABLE, countryName, once, read } from "../data";
import { REGIONS } from "./regions";

// All entities, whatever the state of their LEI, split in four ways. Each way is one query of an
// outer and an inner code and a count, in which every LEI falls once, so all four add up to the
// register. Each is read when it is first picked.

/** The ways to split the register, in the order offered. */
export const SPLITS = ["category", "ownership", "jurisdiction", "registration"] as const;
export type SplitId = (typeof SPLITS)[number];

/** What a tile is filled with: a meaning of `COLOUR`. */
export type Tone = "entity" | "fund" | "parent" | "foreign" | "context";

/** A tile: some entities, and the groups they fall into, if they are split any further. */
export interface Group {
  /** Its code, unique among its siblings. */
  readonly id: string;
  readonly label: string;
  readonly tone: Tone;
  /** What puts an entity in it, where the label does not say. */
  readonly meaning?: string;
  readonly entities: number;
  /** The largest first, but for a remainder of the smallest, which is last; none, or two or more. */
  readonly inside: readonly Group[];
}
type Name = Pick<Group, "label" | "tone" | "meaning">;

const bySize = (a: Group, b: Group): number => b.entities - a.entities || a.id.localeCompare(b.id);
const sum = (groups: readonly Group[]): number => groups.reduce((s, g) => s + g.entities, 0);
/** `groups` as one; a single group inside says nothing its outer one does not, and is left out. */
const gather = (id: string, name: Name, groups: readonly Group[]): Group => ({
  id,
  ...name,
  entities: sum(groups),
  inside: groups.length > 1 ? groups : [],
});

/** Runs a query of `whole`, `part` and `n`, and names its groups: an outer one by its code, an inner one by both. */
async function split(
  sql: string,
  what: string,
  name: (outer: string, inner?: string) => Name,
): Promise<Group[]> {
  const rows = await read<{ whole: Utf8; part: Utf8; n: Int32 }>(sql, what);
  return [...new Set(rows.map((r) => r.whole))]
    .map((outer) =>
      gather(
        outer,
        name(outer),
        rows
          .filter((r) => r.whole === outer)
          .map((r) => ({
            id: r.part,
            ...name(outer, r.part),
            entities: r.n,
            inside: [],
          }))
          .toSorted(bySize),
      ),
    )
    .toSorted(bySize);
}

const ROOT: Name = { label: "All entities", tone: "entity" };

/** The names of the codes of a split, an inner one under "outer/inner". A code with none names itself. */
const named =
  (names: Readonly<Partial<Record<string, Name>>>) =>
  (outer: string, inner?: string): Name =>
    names[inner === undefined ? outer : `${outer}/${inner}`] ?? {
      label: inner ?? outer,
      tone: "context",
    };

const category = (): Promise<Group[]> =>
  split(
    `select e.entity_category as whole, coalesce(e.entity_sub_category, '') as part, count(*)::int as n
from ${TABLE.entities} as e
group by all`,
    "entities by category",
    named({
      GENERAL: {
        label: "General",
        tone: "entity",
        meaning: "Companies, and all that is none of the other five",
      },
      FUND: { label: "Fund", tone: "fund" },
      SOLE_PROPRIETOR: {
        label: "Sole proprietor",
        tone: "entity",
        meaning: "A person in business in their own name",
      },
      RESIDENT_GOVERNMENT_ENTITY: { label: "Government", tone: "entity" },
      "RESIDENT_GOVERNMENT_ENTITY/LOCAL_GOVERNMENT": { label: "Local", tone: "entity" },
      "RESIDENT_GOVERNMENT_ENTITY/STATE_GOVERNMENT": { label: "State", tone: "entity" },
      "RESIDENT_GOVERNMENT_ENTITY/CENTRAL_GOVERNMENT": { label: "Central", tone: "entity" },
      "RESIDENT_GOVERNMENT_ENTITY/SOCIAL_SECURITY": { label: "Social security", tone: "entity" },
      "RESIDENT_GOVERNMENT_ENTITY/": { label: "No subcategory given", tone: "context" },
      BRANCH: {
        label: "Branch",
        tone: "entity",
        meaning: "An office abroad, part of the same legal person as its head office",
      },
      INTERNATIONAL_ORGANIZATION: { label: "International organisation", tone: "entity" },
    }),
  );

const HOME = "Highest parent it names is in the same country";
const ABROAD = "Highest parent it names is in another country";
const UNKNOWN: Name = { label: "Parent's country not known", tone: "context" };
/**
 * The place of an entity in the trees that accounting parents make, direct (D) and ultimate (U),
 * then what fits the place. A tie that has ended (INACTIVE, 59 rows) and one of an entity to itself
 * (3,286, nearly all self-managed funds) puts nobody in a tree; one whose status does not apply
 * (NULL, 377) does. The reasons that mean a parent exists are those of who-names-a-parent/load.ts.
 */
const ownership = (): Promise<Group[]> =>
  split(
    `with ties as (
  select child_lei, parent_lei, relationship_suffix as kind
  from ${TABLE.relationships}
  where relationship_status <> 'INACTIVE' and child_lei <> parent_lei
), ends as (
  select child_lei as lei, parent_lei as other, kind, true as below from ties
  union all
  select parent_lei, child_lei, kind, false from ties
), members as (
  select s.lei, s.other, s.kind, s.below, e.legal_jurisdiction_country as country
  from ${TABLE.entities} as e
  inner join ends as s on s.lei = e.lei
), tied as (
  select
    m.lei,
    m.country,
    bool_or(m.below and m.kind in ('D', 'U')) as names_one,
    bool_or(not m.below and m.kind in ('D', 'U')) as is_one,
    coalesce(bool_or(not m.below and m.kind in ('D', 'U') and o.country <> m.country), false)
      as reaches_abroad,
    arg_max(o.country, m.kind) filter (m.below and m.kind in ('D', 'U')) as parent_country,
    case
      when bool_or(m.below and m.kind = 'I') then 'branch'
      when bool_or(m.below and m.kind = 'S') then 'subfund'
      when bool_or(m.below and m.kind = 'F') then 'feeder'
      when bool_or(m.below) then 'managed'
      else 'over'
    end as fund_tie
  from members as m
  left join (select distinct lei, country from members) as o on o.lei = m.other
  group by m.lei, m.country
), untied as (
  select
    lei,
    bool_or(list_has_any(exception_reasons, ['NO_LEI', 'NON_PUBLIC', 'CONSENT_NOT_OBTAINED',
      'BINDING_LEGAL_COMMITMENTS', 'DETRIMENT_NOT_EXCLUDED', 'DISCLOSURE_DETRIMENTAL',
      'LEGAL_OBSTACLES'])) as unnamed,
    arg_min(exception_reasons[1], exception_suffix) as reason
  from ${TABLE.exceptions}
  where lei not in (select lei from tied)
  group by lei
), counted as (
  select
    case
      when is_one and names_one then 'middle'
      when is_one then 'head'
      when names_one then 'bottom'
      else 'tied'
    end as whole,
    case
      when is_one and not names_one then if(reaches_abroad, 'abroad', 'home')
      when not names_one then fund_tie
      when parent_country = country then 'home'
      when parent_country <> country then 'abroad'
      else 'unknown'
    end as part,
    count(*) as n
  from tied
  group by all
  union all
  select 'alone', if(unnamed, 'unnamed', reason), count(*) from untied group by all
)
select whole, part, n::int as n from counted
union all
-- Whoever is left has neither a tie nor a reason.
select 'alone', 'silent', ((select count(lei) from ${TABLE.entities}) - sum(n))::int from counted`,
    "entities by their place in a group",
    named({
      head: {
        label: "Heads a group",
        tone: "parent",
        meaning: "Named as a parent, and names none itself",
      },
      "head/home": { label: "All children at home", tone: "parent" },
      "head/abroad": {
        label: "Children abroad",
        tone: "foreign",
        meaning: "At least one child is in another country",
      },
      middle: {
        label: "In the middle",
        tone: "parent",
        meaning: "Named as a parent, and names one itself",
      },
      "middle/home": { label: "Parent at home", tone: "parent", meaning: HOME },
      "middle/abroad": { label: "Parent abroad", tone: "foreign", meaning: ABROAD },
      "middle/unknown": UNKNOWN,
      bottom: {
        label: "At the bottom",
        tone: "parent",
        meaning: "Names a parent, and nobody names it as one",
      },
      "bottom/home": { label: "Parent at home", tone: "parent", meaning: HOME },
      "bottom/abroad": { label: "Parent abroad", tone: "foreign", meaning: ABROAD },
      "bottom/unknown": UNKNOWN,
      tied: {
        label: "Fund or branch tie only",
        tone: "fund",
        meaning: "No accounting tie, but one to a manager, umbrella, master fund or head office",
      },
      "tied/managed": { label: "Names a manager", tone: "fund" },
      "tied/subfund": { label: "Names an umbrella fund", tone: "fund" },
      "tied/feeder": { label: "Names a master fund", tone: "fund" },
      "tied/branch": { label: "Names a head office", tone: "fund" },
      "tied/over": {
        label: "Is named by others",
        tone: "fund",
        meaning: "The manager, umbrella, master fund or head office of others",
      },
      alone: {
        label: "Stands alone",
        tone: "entity",
        meaning: "Names no other entity, and none names it",
      },
      "alone/NATURAL_PERSONS": { label: "People control it", tone: "entity" },
      "alone/NON_CONSOLIDATING": { label: "Its owners need not consolidate", tone: "entity" },
      "alone/NO_KNOWN_PERSON": { label: "No known person controls it", tone: "entity" },
      "alone/unnamed": {
        label: "Has a parent, not named",
        tone: "entity",
        meaning: "A reason it gives means that a parent exists",
      },
      "alone/silent": { label: "Gives no reason", tone: "context" },
    }),
  );

/** The share of all entities from which a country has a tile of its own in the first view. */
export const OWN_TILE = 0.01;
/** The id of a group that is the smallest of its siblings folded together. */
export const REMAINDER = "others";
/** Codes GLEIF uses in place of a country's, and the four entities with none. */
export const NOT_PLACES: Readonly<Partial<Record<string, string>>> = {
  XX: "International bodies",
  UN: "United Nations",
  EU: "European Union",
  "": "Not stated",
};
const REGION_WORDS: Readonly<Partial<Record<string, string>>> = {
  US: "state",
  CA: "province",
  AE: "emirate",
};
const jurisdiction = async (): Promise<Group[]> => {
  const all = await split(
    `select
  coalesce(e.legal_jurisdiction_country, '') as whole,
  if(e.legal_jurisdiction like '%-%', e.legal_jurisdiction, '') as part,
  count(*)::int as n
from ${TABLE.entities} as e
group by all`,
    "entities by jurisdiction",
    (country, region) => ({
      label:
        region === undefined
          ? (NOT_PLACES[country] ?? countryName(country))
          : region === ""
            ? `No ${REGION_WORDS[country] ?? "region"} given`
            : (REGIONS[region] ?? region),
      // All of one colour. No region given is not grey: in half of the few countries with any it is
      // nearly everyone, as in the United Kingdom, where it takes in England and Wales. And too few
      // state no country (four) for a grey tile to be seen.
      tone: "entity",
    }),
  );
  const own = OWN_TILE * sum(all);
  const small = all.filter((g) => g.entities < own);
  return [
    ...all.filter((g) => g.entities >= own),
    gather(REMAINDER, { label: `${String(small.length)} others`, tone: "entity" }, small),
  ];
};

const registration = (): Promise<Group[]> => {
  const current: Name = { label: "Current", tone: "entity", meaning: "Renewed when due" };
  const lapsed: Name = {
    label: "Lapsed",
    tone: "context",
    meaning: "The LEI was not renewed when due",
  };
  const archival: Name = { label: "Moving, to be archived", tone: "context" };
  const retired: Name = {
    label: "Retired",
    tone: "context",
    meaning: "The LEI was closed, as the entity has ceased",
  };
  return split(
    `select e.entity_status as whole, e.registration_status as part, count(*)::int as n
from ${TABLE.entities} as e
group by all`,
    "entities by status",
    named({
      ACTIVE: { label: "Active", tone: "entity", meaning: "Registered and operating" },
      "ACTIVE/ISSUED": current,
      "ACTIVE/LAPSED": lapsed,
      "ACTIVE/PENDING_TRANSFER": { label: "Moving to another issuer", tone: "context" },
      "ACTIVE/PENDING_ARCHIVAL": archival,
      INACTIVE: { label: "Ceased", tone: "context", meaning: "No longer registered or operating" },
      "INACTIVE/RETIRED": retired,
      "INACTIVE/LAPSED": lapsed,
      "INACTIVE/PENDING_ARCHIVAL": archival,
      NULL: {
        label: "Status does not apply",
        tone: "context",
        meaning: "Neither active nor ceased, by the register",
      },
      "NULL/DUPLICATE": {
        label: "Duplicate",
        tone: "context",
        meaning: "Another LEI stands for the same entity",
      },
      "NULL/ANNULLED": { label: "Annulled", tone: "context", meaning: "Issued in error" },
      "NULL/ISSUED": current,
      "NULL/RETIRED": { label: "Retired", tone: "context", meaning: "The LEI was closed" },
    }),
  );
};

const QUERIES = { category, ownership, jurisdiction, registration } as const satisfies Record<
  SplitId,
  () => Promise<Group[]>
>;
const load = (id: SplitId) => once(async () => gather("all", ROOT, await QUERIES[id]()));
/** The register under each split: one group of every entity. */
export const LOAD = {
  category: load("category"),
  ownership: load("ownership"),
  jurisdiction: load("jurisdiction"),
  registration: load("registration"),
} as const satisfies Record<SplitId, () => Promise<Group>>;
