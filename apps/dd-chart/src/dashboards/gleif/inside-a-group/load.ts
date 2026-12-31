import type { Int32, Utf8 } from "apache-arrow";
import { COLOUR, once, read, TABLE } from "../data";
import { GROUPS, type GroupId } from "./groups";

/** The ties that place an entity, the closest first: where it reports several, the first is drawn. */
export const TIES = {
  D: { label: "Direct parent", says: "In the accounts of" },
  S: { label: "Umbrella fund", says: "Sub-fund of" },
  F: { label: "Master fund", says: "Feeder to" },
  M: { label: "Fund manager", says: "Managed by" },
  I: { label: "Head office", says: "Branch of" },
} as const;
export type Tie = keyof typeof TIES;
const isTie = (code: string): code is Tie => Object.hasOwn(TIES, code);

/** What a dot's colour says. A fund is a fund wherever it is; the rest are parted by country. */
export const PLACES = {
  head: { label: "Head of the group", colour: COLOUR.parent },
  home: { label: "Same country as the head", colour: COLOUR.entity },
  abroad: { label: "Another country", colour: COLOUR.foreign },
  fund: { label: "Fund", colour: COLOUR.fund },
  unstated: { label: "Country not stated", colour: COLOUR.context },
} as const;
export type Place = keyof typeof PLACES;

/** An entity, hung from the one above it. */
export interface Entity {
  readonly lei: string;
  /** Its name as published, or its LEI where it joined the group after the names were taken. */
  readonly name: string;
  /** The country whose law it was formed under, ISO 3166-1, or "". */
  readonly country: string;
  readonly place: Place;
  /** GENERAL, FUND or BRANCH, as published. */
  readonly category: string;
  /** Of its LEI: ISSUED, LAPSED and others. */
  readonly status: string;
  /** Steps from the head, which is 0. */
  readonly level: number;
  /** The head has neither. */
  readonly above: { readonly entity: Entity; readonly tie: Tie } | undefined;
  /** Directly under it: those with most under them first, then home, abroad, funds. */
  readonly children: readonly Entity[];
  /** Under it at any level. */
  readonly under: number;
}

export interface Group {
  readonly id: GroupId;
  readonly label: string;
  readonly head: Entity;
  /** Everything but the head, level by level. */
  readonly entities: readonly Entity[];
  readonly levels: number;
  /** The countries the head and its entities were formed in. */
  readonly countries: number;
  readonly count: Readonly<Record<Place, number>>;
  readonly lapsed: number;
  /** From the head to the deepest entity, the first by LEI where several are as deep. */
  readonly chain: readonly Entity[];
  /** How many entities are as deep as that one. */
  readonly atDeepest: number;
  /** Name the head as their manager, wherever they are drawn. */
  readonly managed: number;
  /** Name the head as ultimate parent, but no chain of ties inside the group joins them to it. */
  readonly leftOut: number;
}

export interface Groups {
  readonly groups: readonly Group[];
  /** Of every group in the register that has a head: how many have how many levels of direct parents. */
  readonly depths: readonly { readonly levels: number; readonly groups: number }[];
}

/**
 * Everything under each head, by any tie but that to an ultimate parent, which says nothing of what
 * lies between. `union` and not `union all`: nine pairs of entities are each other's parent, and
 * would go round for ever. A tie of INACTIVE status has ended.
 */
const REACH = `heads(place, head) as (
  values ${GROUPS.map((g, i) => `(${String(i)}, '${g.head}')`).join(", ")}
), ties as (
  select child_lei, parent_lei, relationship_suffix as tie
  from ${TABLE.relationships}
  where relationship_status <> 'INACTIVE' and child_lei <> parent_lei
), reach(place, lei) as (
  select place, head from heads
  union
  select reach.place, ties.child_lei
  from reach
  inner join ties on ties.parent_lei = reach.lei and ties.tie <> 'U'
)`;

/** Each entity once, with the closest of its ties that stays inside the group. */
const ENTITIES = `with recursive ${REACH}, best as (
  select r.place, r.lei, arg_min(t.parent_lei, strpos('${Object.keys(TIES).join("")}', t.tie)) as parent,
    arg_min(t.tie, strpos('${Object.keys(TIES).join("")}', t.tie)) as tie,
    count(*) filter (t.tie = 'M' and t.parent_lei = heads.head) as managed
  from reach as r
  inner join ties as t on t.child_lei = r.lei and t.tie <> 'U'
  inner join reach as up on up.place = r.place and up.lei = t.parent_lei
  inner join heads on heads.place = r.place
  group by r.place, r.lei
)
select r.place::int as place, r.lei, coalesce(b.parent, '') as parent, coalesce(b.tie, '') as tie,
  coalesce(e.legal_jurisdiction_country, '') as country, e.entity_category as category,
  e.registration_status as status, coalesce(b.managed, 0)::int as managed
from reach as r
inner join ${TABLE.entities} as e on e.lei = r.lei
left join best as b on b.place = r.place and b.lei = r.lei
order by r.place, r.lei`;

/** The entities that name a head as ultimate parent and are not reached from it. */
const LEFT_OUT = `with recursive ${REACH}
select h.place::int as place, count(t.child_lei)::int as entities
from heads as h
left join ties as t on t.parent_lei = h.head and t.tie = 'U'
  and not exists (from reach as r where r.place = h.place and r.lei = t.child_lei)
group by h.place`;

/** Walks up from every child to the top of its chain of direct parents; a cycle has no top. */
const DEPTHS = `with recursive direct as (
  select child_lei as child, parent_lei as parent
  from ${TABLE.relationships}
  where relationship_suffix = 'D' and relationship_status <> 'INACTIVE' and child_lei <> parent_lei
), up(child, top, steps) as (
  select child, parent, 1 from direct
  union all
  select up.child, direct.parent, up.steps + 1
  from up
  inner join direct on direct.child = up.top
  where up.steps < 20
), heads as (
  select top, max(steps) as levels from up anti join direct on direct.child = up.top group by top
)
select levels::int as levels, count(*)::int as groups from heads group by levels order by levels`;

/** An entity while its group is being built, before anything under it is known. */
interface Draft extends Entity {
  readonly above: { readonly entity: Draft; readonly tie: Tie } | undefined;
  readonly children: Draft[];
  under: number;
}

export const loadGroups = once(async (): Promise<Groups> => {
  const [{ NAMES }, rows, leftOut, depths] = await Promise.all([
    import("./names"),
    read<{
      place: Int32;
      lei: Utf8;
      parent: Utf8;
      tie: Utf8;
      country: Utf8;
      category: Utf8;
      status: Utf8;
      managed: Int32;
    }>(ENTITIES, "entities of the six groups"),
    read<{ place: Int32; entities: Int32 }>(LEFT_OUT, "ultimate parents of the six groups"),
    read<{ levels: Int32; groups: Int32 }>(DEPTHS, "chains of direct parents"),
  ]);
  const ORDER = { head: 0, home: 1, abroad: 2, unstated: 3, fund: 4 } as const satisfies Record<
    Place,
    number
  >;
  const groups = GROUPS.flatMap(({ id, label, head: lei }, place): Group[] => {
    const own = rows.filter((r) => r.place === place);
    const top = own.find((r) => r.lei === lei);
    // A head that has left the register takes its group with it, and not the section.
    if (top === undefined) return [];
    const under = new Map<string, (typeof own)[number][]>();
    for (const row of own) {
      if (row.lei !== lei) under.set(row.parent, [...(under.get(row.parent) ?? []), row]);
    }
    const draft = (row: (typeof own)[number], above?: Draft["above"]): Draft => ({
      lei: row.lei,
      name: NAMES.get(row.lei.slice(-8)) ?? row.lei,
      country: row.country,
      category: row.category,
      status: row.status,
      place:
        above === undefined
          ? "head"
          : row.category === "FUND"
            ? "fund"
            : row.country === ""
              ? "unstated"
              : row.country === top.country
                ? "home"
                : "abroad",
      level: above === undefined ? 0 : above.entity.level + 1,
      above,
      children: [],
      under: 0,
    });
    // Level by level from the head, so a cycle that the ties might hold one day is never entered.
    const head = draft(top);
    const all = [head];
    for (const entity of all) {
      for (const row of under.get(entity.lei) ?? []) {
        if (isTie(row.tie)) entity.children.push(draft(row, { entity, tie: row.tie }));
      }
      all.push(...entity.children);
    }
    for (const entity of all.toReversed()) {
      entity.children.sort(
        (a, b) => b.under - a.under || ORDER[a.place] - ORDER[b.place] || (a.lei < b.lei ? -1 : 1),
      );
      if (entity.above !== undefined) entity.above.entity.under += entity.under + 1;
    }
    const entities = all.slice(1);
    const levels = Math.max(...all.map((e) => e.level));
    const deepest = all
      .filter((e) => e.level === levels)
      .toSorted((a, b) => (a.lei < b.lei ? -1 : 1));
    const count = (p: Place): number => entities.filter((e) => e.place === p).length;
    return [
      {
        id,
        label,
        head,
        entities,
        levels,
        countries: new Set(all.map((e) => e.country).filter((c) => c !== "")).size,
        count: {
          head: 1,
          home: count("home"),
          abroad: count("abroad"),
          fund: count("fund"),
          unstated: count("unstated"),
        },
        lapsed: entities.filter((e) => e.status === "LAPSED").length,
        chain: wayUp(deepest[0] ?? head).toReversed(),
        atDeepest: deepest.length,
        managed: own.reduce((sum, r) => sum + r.managed, 0),
        leftOut: leftOut.find((r) => r.place === place)?.entities ?? 0,
      },
    ];
  });
  return { groups, depths };
});

/** The entity, the one above it, and so on to the head. */
export const wayUp = (entity: Entity): readonly Entity[] =>
  entity.above === undefined ? [entity] : [entity, ...wayUp(entity.above.entity)];
