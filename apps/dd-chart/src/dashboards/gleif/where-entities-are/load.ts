import type { Int32, Utf8 } from "apache-arrow";
import type { FeatureCollection } from "geojson";
import { feature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import landUrl from "world-atlas/land-110m.json?url";
import { TABLE, countryName, once, read } from "../data";
import { ANCHORS } from "./places";

// Entities by the country or territory whose law they are under (legal_jurisdiction_country), and
// whether their LEI is current (ISSUED) or lapsed (LAPSED). Retired, duplicate, annulled and pending
// records are counted once, for the caption, and are in no other number. Three short columns of
// lei_entities, 2.4 MB.

/** One country or territory. */
export interface Place {
  /** ISO 3166-1, or one of `NOT_PLACES`. */
  readonly code: string;
  readonly name: string;
  /** LEIs that are issued and renewed. */
  readonly current: number;
  /** LEIs that were not renewed when due. */
  readonly lapsed: number;
  /** The two together: the size of its circle and of its bar. */
  readonly total: number;
  /** How many of the total are funds. */
  readonly funds: number;
}

export interface World {
  /** Every country and territory with a current or lapsed LEI, the largest total first. */
  readonly places: readonly [Place, ...Place[]];
  /** The codes that are not of a place, the largest first. */
  readonly others: readonly Place[];
  /** Current LEIs of every row, places or not: what a share of all current LEIs is a share of. */
  readonly current: number;
  /** Places with a current LEI. */
  readonly reach: number;
  /** The most current LEIs any `TOP` places hold together. */
  readonly topCurrent: number;
  /** The median share that is current, over the `sized` places with at least `SIZED` LEIs. */
  readonly median: number;
  readonly sized: number;
  /** Records left out: retired, duplicate, annulled and pending. */
  readonly leftOut: number;
  /** Members of the UN with no current or lapsed LEI, by name. */
  readonly absent: readonly string[];
  readonly land: FeatureCollection;
}

/** How many places the title adds up, and the strip marks off. */
export const TOP = 10;
/** The fewest LEIs of a place whose share is worth ranking. */
export const SIZED = 1_000;

/** Codes GLEIF uses in place of a country's. */
const NOT_PLACES: ReadonlyMap<string, string> = new Map([
  ["XX", "International bodies"],
  ["UN", "United Nations"],
  ["EU", "European Union"],
]);
/** Names too long for a row of the strip or the heading of a tooltip, or not as people say them. */
const SHORT: ReadonlyMap<string, string> = new Map([
  ["VG", "British Virgin Islands"],
  ["VI", "US Virgin Islands"],
  ["UM", "US Outlying Islands"],
]);
/**
 * The members of the UN with no LEI under their law on 30 December 2026: all 193 (un.org, "Member
 * States") were set against the table by hand. A name is dropped here as soon as it has one.
 */
const NO_LEI = ["CU", "ER", "KP", "TV"] as const;

type Shapes = Topology<{ land: GeometryCollection }>;
/** The shape of world-atlas's land file, checked where it enters as JSON. */
function isShapes(value: unknown): value is Shapes {
  if (typeof value !== "object" || value === null) return false;
  if (!("type" in value) || value.type !== "Topology" || !("objects" in value)) return false;
  return typeof value.objects === "object" && value.objects !== null && "land" in value.objects;
}

export const loadWorld = once(async (): Promise<World> => {
  const [rows, land] = await Promise.all([
    read<{ code: Utf8; current: Int32; lapsed: Int32; funds: Int32; left_out: Int32 }>(
      `select coalesce(e.legal_jurisdiction_country, '') as code,
  (count(*) filter (where e.registration_status = 'ISSUED'))::int as current,
  (count(*) filter (where e.registration_status = 'LAPSED'))::int as lapsed,
  (count(*) filter (where e.entity_category = 'FUND'
    and e.registration_status in ('ISSUED', 'LAPSED')))::int as funds,
  (count(*) filter (where e.registration_status not in ('ISSUED', 'LAPSED')))::int as left_out
from ${TABLE.entities} as e
group by all
order by current + lapsed desc, code`,
      "entities by country",
    ),
    (async () => {
      const response = await fetch(landUrl);
      if (!response.ok) throw new Error(`land shapes: HTTP ${String(response.status)}`);
      const shapes: unknown = await response.json();
      if (!isShapes(shapes)) throw new Error("land shapes are not a world-atlas topology");
      return feature(shapes, shapes.objects.land);
    })(),
  ]);

  const all = rows
    .map((r): Place => ({
      code: r.code,
      name:
        NOT_PLACES.get(r.code) ??
        SHORT.get(r.code) ??
        (r.code === "" ? "Not stated" : countryName(r.code)),
      current: r.current,
      lapsed: r.lapsed,
      total: r.current + r.lapsed,
      funds: r.funds,
    }))
    .filter((p) => p.total > 0);
  const isPlace = (p: Place): boolean => p.code !== "" && !NOT_PLACES.has(p.code);
  const [first, ...rest] = all.filter(isPlace);
  if (first === undefined) throw new Error("No country in the entities");
  const places = [first, ...rest] as const;
  const unanchored = places.filter((p) => !ANCHORS.has(p.code)).map((p) => p.code);
  if (unanchored.length > 0)
    console.warn(`Not on the map, for want of an anchor: ${unanchored.join(", ")}`);

  const shares = places
    .filter((p) => p.total >= SIZED)
    .map((p) => p.current / p.total)
    .toSorted((a, b) => a - b);
  const half = shares.length / 2;
  return {
    places,
    others: all.filter((p) => !isPlace(p)),
    current: all.reduce((sum, p) => sum + p.current, 0),
    reach: places.filter((p) => p.current > 0).length,
    topCurrent: places
      .map((p) => p.current)
      .toSorted((a, b) => b - a)
      .slice(0, TOP)
      .reduce((sum, n) => sum + n, 0),
    // The middle one, or the mean of the middle two.
    median: ((shares[Math.ceil(half) - 1] ?? 0) + (shares[Math.floor(half)] ?? 0)) / 2,
    sized: shares.length,
    leftOut: rows.reduce((sum, r) => sum + r.left_out, 0),
    absent: NO_LEI.filter((code) => !places.some((p) => p.code === code)).map(countryName),
    land,
  };
});
