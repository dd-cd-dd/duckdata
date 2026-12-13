import { geoPath } from "d3-geo";
import type { MultiLineString } from "geojson";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import atlasUrl from "us-atlas/counties-albers-10m.json?url";
import { STATES, loadCounties, loadNational } from "../data";

/** The years a span can start from: the first year, the first of the NAICS-era series, the last before the pandemic. */
export const FROM_YEARS = [1990, 2001, 2019] as const;
export type From = (typeof FROM_YEARS)[number];

/** One year's figure for a map county: its average jobs, or why it has none. */
export type Figure =
  | { readonly kind: "jobs"; readonly jobs: number }
  | { readonly kind: "withheld" }
  | { readonly kind: "absent" };

/** A county of the atlas, its two years' figures and their change when both years have one. */
export interface County {
  /** The atlas id: a five-digit county FIPS code of 2019. */
  readonly id: string;
  readonly name: string;
  /** SVG path in the atlas's own 975 x 610 Albers USA coordinates. */
  readonly d: string;
  readonly from: Figure;
  readonly to: Figure;
  readonly outcome:
    | { readonly kind: "change"; readonly change: number }
    | { readonly kind: "none"; readonly why: string };
}

export interface Comparison {
  readonly from: number;
  readonly to: number;
  /** Every atlas county, comparable or not, in atlas order. */
  readonly counties: readonly County[];
  /** National jobs in each year, from national_annual's own total row (with the unknown-county jobs). */
  readonly nation: { readonly from: number; readonly to: number };
}

export interface Atlas {
  readonly counties: readonly { readonly id: string; readonly name: string; readonly d: string }[];
  /** Borders between states, and the nation's outline. */
  readonly borders: string;
  readonly outline: string;
  /** Each state's own outline, by two-digit FIPS code. */
  readonly states: ReadonlyMap<string, string>;
}

export const WIDTH = 975;
export const HEIGHT = 610;

type Shapes = Topology<{
  counties: GeometryCollection<{ name: string }>;
  states: GeometryCollection<{ name: string }>;
  nation: GeometryCollection;
}>;

/** The shape of us-atlas's counties file, checked where it enters as JSON. */
function isShapes(value: unknown): value is Shapes {
  if (typeof value !== "object" || value === null) return false;
  if (!("type" in value) || value.type !== "Topology" || !("objects" in value)) return false;
  const objects = value.objects;
  return (
    typeof objects === "object" &&
    objects !== null &&
    "counties" in objects &&
    "states" in objects &&
    "nation" in objects
  );
}

let atlas: Promise<Atlas> | undefined;

/** us-atlas 3.0.1's counties (2017 boundaries), already projected to Albers USA. */
export function loadAtlas(): Promise<Atlas> {
  atlas ??= (async () => {
    const response = await fetch(atlasUrl);
    if (!response.ok) throw new Error(`county shapes: HTTP ${String(response.status)}`);
    const shapes: unknown = await response.json();
    if (!isShapes(shapes)) throw new Error("county shapes are not a us-atlas topology");
    const path = geoPath();
    const line = (geometry: MultiLineString) => path(geometry) ?? "";
    return {
      counties: feature(shapes, shapes.objects.counties).features.map((f) => {
        const id = String(f.id);
        return {
          id,
          name: `${f.properties.name}, ${STATES.get(id.slice(0, 2))?.name ?? ""}`,
          d: path(f) ?? "",
        };
      }),
      borders: line(mesh(shapes, shapes.objects.states, (a, b) => a !== b)),
      outline: line(mesh(shapes, shapes.objects.nation)),
      states: new Map(
        feature(shapes, shapes.objects.states).features.map((f) => [String(f.id), path(f) ?? ""]),
      ),
    };
  })();
  return atlas;
}

/**
 * QCEW codes that are the same land as an atlas county under another code: renamed (Shannon to
 * Oglala Lakota SD, Wade Hampton to Kusilvak AK), independent cities folded into their county
 * (Bedford city and Clifton Forge VA), and Valdez-Cordova AK, split in two in 2019 QCEW codes from 2023.
 * Their jobs are added to the atlas county's, so the comparison is of the same ground.
 */
const SAME_LAND: Readonly<Record<string, string>> = {
  "46113": "46102",
  "02270": "02158",
  "51515": "51019",
  "51560": "51005",
  "02063": "02261",
  "02066": "02261",
};

/** One year's county figures by atlas id; a county withheld in any of its parts is withheld. */
async function byAtlasId(year: number) {
  const counties = new Map<string, { name: string; figure: Figure }>();
  for (const row of await loadCounties(year)) {
    const id = SAME_LAND[row.code] ?? row.code;
    const was = counties.get(id);
    const figure: Figure =
      row.published === null || was?.figure.kind === "withheld"
        ? { kind: "withheld" }
        : {
            kind: "jobs",
            jobs: row.published.jobs + (was?.figure.kind === "jobs" ? was.figure.jobs : 0),
          };
    // The county's own row names it; a part folded in only names it until that row comes.
    counties.set(id, { name: id === row.code || was === undefined ? row.name : was.name, figure });
  }
  return counties;
}

const CT_REGIONS = 2024;

/** Every atlas county, compared between `from` and the latest year. */
export async function loadComparison(from: From): Promise<Comparison> {
  const { latest: to, rows } = await loadNational();
  const [shapes, a, b] = await Promise.all([loadAtlas(), byAtlasId(from), byAtlasId(to)]);
  const nation = (year: number) => {
    const row = rows.find((r) => r.year === year && r.level === "total");
    if (row === undefined) throw new Error(`national_annual has no total for ${String(year)}`);
    return row.jobs;
  };
  const counties = shapes.counties.map((shape): County => {
    const was = a.get(shape.id);
    const now = b.get(shape.id);
    const fromFigure: Figure = was?.figure ?? { kind: "absent" };
    const toFigure: Figure = now?.figure ?? { kind: "absent" };
    const why = (year: number, figure: Figure) =>
      figure.kind === "withheld"
        ? `Withheld in ${String(year)} to protect employers' confidentiality.`
        : shape.id.startsWith("09") && year >= CT_REGIONS
          ? `Connecticut reports nine planning regions instead of its counties from ${String(CT_REGIONS)}; they have no county to compare with.`
          : `No county with this code in ${String(year)}: its boundaries were drawn differently then.`;
    return {
      id: shape.id,
      name: now?.name ?? was?.name ?? shape.name,
      d: shape.d,
      from: fromFigure,
      to: toFigure,
      outcome:
        fromFigure.kind !== "jobs"
          ? { kind: "none", why: why(from, fromFigure) }
          : toFigure.kind !== "jobs"
            ? { kind: "none", why: why(to, toFigure) }
            : { kind: "change", change: toFigure.jobs / fromFigure.jobs - 1 },
    };
  });
  return { from, to, counties, nation: { from: nation(from), to: nation(to) } };
}
