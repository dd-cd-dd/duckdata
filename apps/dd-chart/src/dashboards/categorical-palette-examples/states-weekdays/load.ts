import type { Float64, Int32, Utf8 } from "apache-arrow";
import { geoArea } from "d3-geo";
import type { Feature, MultiPolygon, Polygon } from "geojson";
import { feature } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import atlasUrl from "us-atlas/states-10m.json?url";
import { query } from "../../../access";
import { STATES } from "../../qcew/data";

/** The latest May of OEWS. */
export const YEAR = 2025;
/** Categories on the map: the remainders of a division by five. */
export const REMAINDERS = [0, 1, 2, 3, 4] as const;

export interface State {
  readonly fips: string;
  readonly name: string;
  readonly abbr: string;
  readonly shape: Feature<Polygon | MultiPolygon>;
  /** Its largest piece, which carries the label. */
  readonly mainland: Polygon;
  /** The median annual salary, USD, and its category; BLS does not publish one for every state. */
  readonly salary:
    | { readonly published: true; readonly usd: number; readonly remainder: number }
    | { readonly published: false };
}

type Shapes = Topology<{ states: GeometryCollection<{ name: string }> }>;

function isShapes(value: unknown): value is Shapes {
  return (
    typeof value === "object" &&
    value !== null &&
    "type" in value &&
    value.type === "Topology" &&
    "objects" in value &&
    typeof value.objects === "object" &&
    value.objects !== null &&
    "states" in value.objects
  );
}

/**
 * The 50 states and DC with software developers' (SOC 15-1252) median salary, modulo five. BLS
 * rounds annual wages to $10, so the dollars themselves leave 0 in every state: the salary is
 * divided in tens of dollars instead.
 */
export async function loadStates(): Promise<readonly State[]> {
  const [shapes, rows] = await Promise.all([
    fetch(atlasUrl).then(async (response): Promise<Shapes> => {
      if (!response.ok) throw new Error(`state shapes: HTTP ${String(response.status)}`);
      const json: unknown = await response.json();
      if (!isShapes(json)) throw new Error("state shapes are not a us-atlas topology");
      return json;
    }),
    query<{ fips: Utf8; usd: Float64 }>(
      `select state_fips as fips, annual_median_wage as usd
from lake.data.bls.oews.state
where year = ${String(YEAR)} and occupation_code = '15-1252' and annual_median_wage is not null`,
    ),
  ]);
  const salaries = new Map(rows.map((r) => [r.fips, r.usd]));
  if (salaries.size === 0) throw new Error(`oews.state has no May ${String(YEAR)} wages`);
  return feature(shapes, shapes.objects.states).features.flatMap(({ geometry, id }): State[] => {
    const fips = String(id);
    const state = STATES.get(fips);
    if (state === undefined || (geometry.type !== "Polygon" && geometry.type !== "MultiPolygon"))
      return [];
    const pieces = (
      geometry.type === "Polygon" ? [geometry.coordinates] : geometry.coordinates
    ).map((coordinates): Polygon => ({ type: "Polygon", coordinates }));
    const usd = salaries.get(fips);
    return [
      {
        fips,
        name: state.name,
        abbr: state.abbr,
        shape: { type: "Feature", geometry, properties: {} },
        mainland: pieces.reduce((a, b) => (geoArea(b) > geoArea(a) ? b : a)),
        salary:
          usd === undefined
            ? { published: false }
            : { published: true, usd, remainder: Math.round(usd / 10) % REMAINDERS.length },
      },
    ];
  });
}

export const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] as const;

export interface Weekday {
  readonly day: (typeof WEEKDAYS)[number];
  readonly series: number;
}

/**
 * Every series of FRED's catalog by the weekday of its last update. `last_updated` is text in
 * FRED's own clock ("2026-11-27 12:59:21-06"), so its first ten characters are the day there. One
 * column, about 3 MB.
 */
export async function loadWeekdays(): Promise<readonly Weekday[]> {
  const rows = await query<{ weekday: Int32; n: Float64 }>(
    `select isodow(left(last_updated, 10)::date)::int as weekday, count(*)::double as n
from lake.raw.fred.catalog.release_series
group by 1`,
  );
  const counts = new Map(rows.map((r) => [r.weekday, r.n]));
  if (counts.size === 0) throw new Error("release_series holds no series");
  return WEEKDAYS.map((day, i) => ({ day, series: counts.get(i + 1) ?? 0 }));
}
