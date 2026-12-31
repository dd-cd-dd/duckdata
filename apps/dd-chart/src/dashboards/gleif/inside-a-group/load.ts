import type { Bool, Utf8 } from "apache-arrow";
import { COLOUR, groupBy, once, read, TABLE } from "../data";
import { GROUPS, type GroupChoice, type GroupId } from "./groups";

/** The ties that place an entity, the closest first: where it reports several, the first is drawn. */
export const TIES = {
  D: { label: "Direct parent", says: "In the accounts of" },
  S: { label: "Umbrella fund", says: "Sub-fund of" },
  F: { label: "Master fund", says: "Feeder to" },
  M: { label: "Fund manager", says: "Managed by" },
  I: { label: "Head office", says: "Branch of" },
} as const;
type Tie = keyof typeof TIES;
const isTie = (code: string): code is Tie => Object.hasOwn(TIES, code);

/** What a dot's colour says. A fund is a fund wherever it is; the rest are parted by country. */
export const PLACES = {
  head: { label: "Head of the group", colour: COLOUR.parent },
  home: { label: "Same country as the head", colour: COLOUR.entity },
  abroad: { label: "Another country", colour: COLOUR.foreign },
  fund: { label: "Fund", colour: COLOUR.fund },
} as const;
type Place = keyof typeof PLACES;
const ORDER = Object.keys(PLACES);

/** An entity, hung from the one above it. */
export interface Entity {
  readonly lei: string;
  /** Its name as published, or its LEI where it joined the group after the names were taken. */
  readonly name: string;
  /** The country whose law it was formed under, ISO 3166-1. */
  readonly country: string;
  readonly place: Place;
  /** GENERAL, FUND or BRANCH, as published. */
  readonly category: string;
  /** Its LEI was not renewed. */
  readonly lapsed: boolean;
  /** Steps from the head, which is 0. */
  readonly level: number;
  /** The head has neither. */
  readonly above: { readonly entity: Entity; readonly tie: Tie } | undefined;
  /** Directly under it: those with most under them first, then home, abroad, funds. */
  readonly children: readonly Entity[];
  /** How many are under it at any level. */
  readonly under: number;
}

export interface Group extends Omit<GroupChoice, "id" | "head"> {
  readonly id: GroupId;
  readonly head: Entity;
  /** Everything but the head. */
  readonly entities: readonly Entity[];
  readonly levels: number;
  /** From the head to the deepest entity, the first by LEI where several are as deep. */
  readonly chain: readonly Entity[];
  /** How many name the head as their manager, wherever they are drawn. */
  readonly managed: number;
  /** How many name the head as ultimate parent, but no chain of ties inside the group joins them to it. */
  readonly leftOut: number;
}

const RANK = `strpos('${Object.keys(TIES).join("")}', t.tie)`;
/**
 * Everything under each head, by any tie but that to an ultimate parent, which says nothing of what
 * lies between; then each entity once, with the closest of its ties inside the group, and none if it
 * only names the head as ultimate parent. `union` and not `union all`: some pairs of entities are
 * each other's parent, and would go round for ever. A tie of INACTIVE status has ended.
 */
const MEMBERS = `with recursive ties as (
  select child_lei, parent_lei, relationship_suffix as tie
  from ${TABLE.relationships}
  where relationship_status <> 'INACTIVE' and child_lei <> parent_lei
), reach(head, lei) as (
  select lei, lei from ${TABLE.entities}
  where lei in (${GROUPS.map((g) => `'${g.head}'`).join(", ")})
  union
  select r.head, t.child_lei
  from reach as r
  inner join ties as t on t.parent_lei = r.lei and t.tie <> 'U'
), members as (
  select head, lei from reach
  union
  select parent_lei, child_lei from ties
  where tie = 'U' and parent_lei in (select head from reach)
)
select m.head, m.lei, coalesce(e.legal_jurisdiction_country, 'ZZ') as country,
  e.entity_category as category, e.registration_status = 'LAPSED' as lapsed,
  coalesce(arg_min(t.parent_lei, ${RANK}), '') as parent,
  coalesce(arg_min(t.tie, ${RANK}), '') as tie,
  coalesce(bool_or(t.tie = 'M' and t.parent_lei = m.head), false) as managed
from members as m
inner join ${TABLE.entities} as e on e.lei = m.lei
left join (ties as t inner join reach as up on up.lei = t.parent_lei and t.tie <> 'U')
  on t.child_lei = m.lei and up.head = m.head
group by all`;

export const loadGroups = once(async (): Promise<readonly Group[]> => {
  const [{ NAMES }, rows] = await Promise.all([
    import("./names"),
    read<{
      head: Utf8;
      lei: Utf8;
      country: Utf8;
      category: Utf8;
      lapsed: Bool;
      parent: Utf8;
      tie: Utf8;
      managed: Bool;
    }>(MEMBERS, "entities of the six groups"),
  ]);
  return GROUPS.flatMap((choice): Group[] => {
    const own = rows.filter((r) => r.head === choice.head);
    const top = own.find((r) => r.lei === choice.head);
    // A head that has left the register takes its group with it, and not the section.
    if (top === undefined) return [];
    const below = groupBy(
      own.filter((r) => r !== top),
      (r) => r.parent,
    );
    const hang = (row: typeof top, above?: Entity["above"]): Entity => {
      const { lei, country, category, lapsed } = row;
      const home = country === top.country ? "home" : "abroad";
      const place: Place = above === undefined ? "head" : category === "FUND" ? "fund" : home;
      const name = NAMES.get(lei.slice(-8)) ?? lei;
      const level = above === undefined ? 0 : above.entity.level + 1;
      const children: Entity[] = [];
      const entity = {
        lei,
        name,
        country,
        place,
        category,
        lapsed,
        level,
        above,
        children,
        under: 0,
      };
      for (const child of below.get(lei) ?? [])
        if (isTie(child.tie)) children.push(hang(child, { entity, tie: child.tie }));
      children.sort(
        (a, b) =>
          b.under - a.under ||
          ORDER.indexOf(a.place) - ORDER.indexOf(b.place) ||
          (a.lei < b.lei ? -1 : 1),
      );
      entity.under = children.reduce((sum, c) => sum + c.under + 1, 0);
      return entity;
    };
    const head = hang(top);
    const entities = branchOf(head).slice(1);
    const levels = Math.max(0, ...entities.map((e) => e.level));
    const [deepest = head] = entities
      .filter((e) => e.level === levels)
      .toSorted((a, b) => (a.lei < b.lei ? -1 : 1));
    return [
      {
        ...choice,
        head,
        entities,
        levels,
        chain: wayUp(deepest).toReversed(),
        managed: own.filter((r) => r.managed).length,
        leftOut: own.length - 1 - entities.length,
      },
    ];
  });
});

/** The entity, the one above it, and so on to the head. */
export const wayUp = (entity: Entity): readonly Entity[] =>
  entity.above === undefined ? [entity] : [entity, ...wayUp(entity.above.entity)];

/** The entity and everything under it. */
export const branchOf = (entity: Entity): readonly Entity[] => [
  entity,
  ...entity.children.flatMap(branchOf),
];
