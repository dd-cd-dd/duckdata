import type { Int32, Utf8 } from "apache-arrow";
import type { FeatureCollection } from "geojson";
import { feature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import landUrl from "world-atlas/land-110m.json?url";
import { TABLE, countryName, once, read } from "../data";

// Entities by the country or territory whose law they are under (legal_jurisdiction_country), and
// whether their LEI is current (ISSUED) or lapsed (LAPSED). Retired, duplicate, annulled and pending
// records are left out. Three short columns of lei_entities, 2.4 MB.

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
  readonly places: readonly Place[];
  /** The codes that are not of a place, the largest first. */
  readonly others: readonly Place[];
  /** Current LEIs of every row, places or not. */
  readonly current: number;
  /** The share of those that the first `TOP` places hold. */
  readonly topShare: number;
  /** Places with a current LEI. */
  readonly reach: number;
  /** Members of the UN with no current or lapsed LEI, by name. */
  readonly absent: readonly string[];
  readonly land: FeatureCollection;
}

/** How many places the title adds up, and the strip marks off. */
export const TOP = 10;

/** Codes GLEIF uses in place of a country's. */
const NOT_PLACES: ReadonlyMap<string, string> = new Map([
  ["XX", "International bodies"],
  ["UN", "United Nations"],
  ["EU", "European Union"],
  ["", "Not stated"],
]);
/**
 * The members of the UN with no LEI under their law on 30 December 2026: all 193 (un.org, "Member
 * States") were set against the table by hand. A name is dropped here as soon as it has one.
 */
const NO_LEI = ["CU", "ER", "KP", "TV"] as const;

type Shapes = Topology<{ land: GeometryCollection }>;
/** The shape of world-atlas's land file, checked where it enters as JSON. */
function isShapes(value: unknown): value is Shapes {
  if (typeof value !== "object" || value === null || !("objects" in value)) return false;
  return typeof value.objects === "object" && value.objects !== null && "land" in value.objects;
}

async function readLand(): Promise<FeatureCollection> {
  const response = await fetch(landUrl);
  if (!response.ok) throw new Error(`land shapes: HTTP ${String(response.status)}`);
  const shapes: unknown = await response.json();
  if (!isShapes(shapes)) throw new Error("land shapes are not a world-atlas topology");
  return feature(shapes, shapes.objects.land);
}

export const loadWorld = once(async (): Promise<World> => {
  const [rows, land] = await Promise.all([
    read<{ code: Utf8; current: Int32; lapsed: Int32; funds: Int32 }>(
      `select coalesce(legal_jurisdiction_country, '') as code,
  count_if(registration_status = 'ISSUED')::int as current,
  count_if(registration_status = 'LAPSED')::int as lapsed,
  count_if(entity_category = 'FUND')::int as funds
from ${TABLE.entities}
where registration_status in ('ISSUED', 'LAPSED')
group by all
order by count(*) desc, code`,
      "entities by country",
    ),
    readLand(),
  ]);

  const all = rows.map(({ code, current, lapsed, funds }): Place => ({
    code,
    name: NOT_PLACES.get(code) ?? countryName(code),
    current,
    lapsed,
    total: current + lapsed,
    funds,
  }));
  const places = all.filter((p) => !NOT_PLACES.has(p.code));
  const currentOf = (some: readonly Place[]) => some.reduce((sum, p) => sum + p.current, 0);
  return {
    places,
    others: all.filter((p) => NOT_PLACES.has(p.code)),
    current: currentOf(all),
    topShare: currentOf(places.slice(0, TOP)) / currentOf(all),
    reach: places.filter((p) => p.current > 0).length,
    absent: NO_LEI.filter((code) => !places.some((p) => p.code === code)).map(countryName),
    land,
  };
});
