import { COLOUR } from "../data";
import { formatCount, formatPercent, formatPercentWhole, plural } from "../format";
import type { KeyItem } from "../Key.svelte";
import { NOT_PLACES, OWN_TILE, REMAINDER, type Group, type SplitId } from "./load";

// What the section says of each split. The figures in the words come from the rows.

/** A share with the digits a small one needs, and none shown as nothing or as all: "88.5%", "0.23%", "under 0.01%". */
export const formatShare = (share: number): string =>
  share < 0.0001
    ? "under 0.01%"
    : share > 0.9999 && share < 1
      ? "over 99.99%"
      : formatPercent(share, share < 0.01 ? 2 : 1);

interface Words {
  /** On its radio button. */
  readonly name: string;
  readonly title: (root: Group) => string;
  /** The title by the publish of 2026-12-30 16:00 UTC, until the rows are read. */
  readonly before: string;
  readonly note: string;
  /** None where every tile is one colour. */
  readonly key: readonly KeyItem[];
  /** Over the table's first column. */
  readonly column: string;
  readonly summary: (root: Group) => string;
  readonly caption: (root: Group) => readonly string[];
  /** Under the table. */
  readonly detail?: readonly string[];
}

/** The group inside `root` of that code, and of a second one inside it. */
const inside = (root: Group, ...ids: readonly string[]): Group => {
  const [id, ...rest] = ids;
  if (id === undefined) return root;
  const group = root.inside.find((g) => g.id === id);
  if (group === undefined) throw new Error(`No ${id} in ${root.label}`);
  return inside(group, ...rest);
};
const parts = (root: Group): number => root.inside.reduce((n, g) => n + g.inside.length, 0);
/** Every country, those folded into one tile too, the largest first. */
const countries = (root: Group): readonly Group[] =>
  root.inside
    .flatMap((g) => (g.id === REMAINDER ? g.inside : [g]))
    .toSorted((a, b) => b.entities - a.entities);
const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];

export const WORDS: Readonly<Record<SplitId, Words>> = {
  category: {
    name: "Category",
    title: (root) => {
      const kinds = inside(root, "RESIDENT_GOVERNMENT_ENTITY").inside.filter((g) => g.id !== "");
      const finer = kinds.reduce((n, g) => n + g.entities, 0);
      return `${formatPercent(inside(root, "GENERAL").entities / root.entities)} of all entities are in one category, General, and only ${formatPercent(finer / root.entities)} have a subcategory`;
    },
    before: "88.5% of all entities are in one category, General, and only 0.2% have a subcategory",
    note: "Only government entities can have a subcategory. General is what is left once the other categories are taken out: mostly companies, but also partnerships, foundations, churches and clubs.",
    key: [
      { label: "Fund", colour: COLOUR.fund },
      { label: "Any other entity", colour: COLOUR.entity },
      { label: "No subcategory given", colour: COLOUR.context },
    ],
    column: "Category, and subcategory",
    summary: (root) =>
      `${plural(root.inside.length, "category", "categories")}, one of them in ${formatCount(parts(root))} parts`,
    caption: (root) => [
      `All ${formatCount(root.entities)} entities the register holds, each once, by the category its issuer recorded, whether its LEI is current, lapsed or closed.`,
      `${formatCount(inside(root, "RESIDENT_GOVERNMENT_ENTITY", "").entities)} of the ${formatCount(inside(root, "RESIDENT_GOVERNMENT_ENTITY").entities)} government entities give no subcategory. No other category has any.`,
    ],
  },
  ownership: {
    name: "Ownership",
    title: (root) => {
      const share = (...ids: readonly string[]): string =>
        formatPercentWhole(ids.reduce((n, id) => n + inside(root, id).entities, 0) / root.entities);
      return `${share("alone")} of entities stand alone: ${share("head", "middle", "bottom")} are in a tree of parents, and ${share("tied")} have only a fund or branch tie`;
    },
    before:
      "90% of entities stand alone: 5% are in a tree of parents, and 5% have only a fund or branch tie",
    note: "A parent is one whose accounts take in the entity, and only one with an LEI can be named. So to stand alone here is to have no tie in the register, not to have no owner.",
    key: [
      {
        label: "In a tree of parents",
        colour: COLOUR.parent,
        gloss: "Names a direct or an ultimate accounting parent, or is named as one",
      },
      {
        label: "With a tie abroad",
        colour: COLOUR.foreign,
        gloss:
          "In a tree of parents, with its highest parent in another country or, at the head, a child there",
      },
      {
        label: "Fund or branch tie only",
        colour: COLOUR.fund,
        gloss:
          "Neither names an accounting parent nor is one, but is tied to a manager, umbrella, master fund or head office, or is one",
      },
      {
        label: "Stands alone",
        colour: COLOUR.entity,
        gloss: "Has none of these ties; grey where it does not say why it names no parent",
      },
    ],
    column: "Place, and what fits it",
    summary: (root) =>
      `${plural(root.inside.length, "place")}, in ${formatCount(parts(root))} parts`,
    caption: () => [
      "Each entity is counted once, in the first place that holds. By direct and ultimate accounting parents it is in the middle if it names one and is named as one, a head if it is only named, and at the bottom if it only names one. Else it has a fund or branch tie only: it names a head office, an umbrella, a master fund or a manager, counted in that order, or is named as one. Else it stands alone.",
    ],
    detail: [
      "Home and abroad compare the countries whose law the two entities are under: with the ultimate parent, or the direct one where no other is named, and for a head with every child. Those that stand alone are split by the first reason given for naming no direct parent, or no ultimate one where that is missing; any reason at either level that means a parent exists puts them under “Has a parent, not named”.",
      "Left out are 59 ties marked as ended, and 3,286 of an entity to itself, nearly all funds that are their own manager. An entity whose only tie is one of these stands alone. The 377 ties whose status is the word NULL, mostly of funds being set up, count.",
    ],
  },
  jurisdiction: {
    name: "Jurisdiction",
    title: (root) => {
      const delaware = inside(root, "US", "US-DE").entities;
      const larger = countries(root).filter((g) => g.entities > delaware).length;
      return `Delaware alone has ${formatCount(delaware)} entities, more than all but ${NUMBERS[larger] ?? formatCount(larger)} countries`;
    },
    before: "Delaware alone has 148,245 entities, more than all but eight countries",
    note: "The place is the one whose law the entity is under, not where it does business. A region is recorded only for some entities of a few countries, so the others are whole.",
    key: [],
    column: "Country or territory, and region",
    summary: (root) =>
      `${formatCount(countries(root).filter((g) => !(g.id in NOT_PLACES)).length)} countries and territories`,
    caption: (root) => {
      const split = countries(root).filter((g) => g.inside.length > 0);
      return [
        `All ${formatCount(root.entities)} entities, each once, by legal jurisdiction, whether the LEI is current, lapsed or closed. A country has a tile of its own from ${formatPercentWhole(OWN_TILE)} of all entities; the ${formatCount(inside(root, REMAINDER).inside.length)} others share one, which opens; ${formatCount(Object.keys(NOT_PLACES).length)} of them are no place but codes for international bodies and for a jurisdiction not stated.`,
        `The register gives a region for some entities of ${formatCount(split.length)} countries: ${new Intl.ListFormat("en-GB", { type: "conjunction" }).format(split.map((g) => g.label))}. “No region given” is the rest of them, as is England and Wales in the United Kingdom.`,
      ];
    },
  },
  registration: {
    name: "Registration",
    title: (root) =>
      `${formatPercentWhole(inside(root, "ACTIVE", "LAPSED").entities / inside(root, "ACTIVE").entities)} of active entities have let their LEI lapse, and ${formatPercentWhole(inside(root, "INACTIVE").entities / root.entities)} of all entities have ceased`,
    before: "38% of active entities have let their LEI lapse, and 8% of all entities have ceased",
    note: "The first level is the state of the entity, the second that of its LEI. A lapsed LEI was not renewed when due, so nobody has checked since that the entity is still active.",
    key: [
      { label: "Current LEI", colour: COLOUR.entity, gloss: "Issued, and renewed when due" },
      {
        label: "Any other",
        colour: COLOUR.context,
        gloss: "Lapsed, retired, a duplicate, annulled, or moving between issuers",
      },
    ],
    column: "Entity status, and registration status",
    summary: (root) =>
      `${plural(root.inside.length, "state of the entity", "states of the entity")}, ${formatCount(parts(root))} with the state of the LEI`,
    caption: (root) => [
      `All ${formatCount(root.entities)} entities, each once, by entity status and then registration status. Current is ISSUED in the register, Ceased is INACTIVE, and “Status does not apply” is the word NULL.`,
      "Duplicate and annulled LEIs were never, or are no longer, those of an entity of their own. They are kept here so that the tiles add up to the register.",
    ],
  },
};
