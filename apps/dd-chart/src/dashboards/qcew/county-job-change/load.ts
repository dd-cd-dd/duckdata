import { geoPath } from "d3-geo";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import atlasUrl from "us-atlas/counties-albers-10m.json?url";
import { loadCounties, loadNational, stateOf } from "../data";

/** The years a span can start from: the first year, the first of the NAICS-era series, the last before the pandemic. */
export const FROM_YEARS = [1990, 2001, 2019] as const;
export type From = (typeof FROM_YEARS)[number];

/** A county's average jobs in one year, or why it has none: "absent" when the year has no such county. */
export type Figure = number | "withheld" | "absent";

export interface County {
  /** The atlas id: a five-digit county FIPS code of 2019. */
  readonly id: string;
  readonly name: string;
  /** SVG path in the atlas's own coordinates. */
  readonly d: string;
  readonly from: Figure;
  readonly to: Figure;
  /** Undefined unless both years have a figure. */
  readonly change: number | undefined;
}

export interface Comparison {
  readonly from: number;
  readonly to: number;
  /** The change in all the nation's jobs. */
  readonly nation: number;
  /** Every atlas county, comparable or not, in atlas order. */
  readonly counties: readonly County[];
  /** Borders between states. */
  readonly borders: string;
  /** Each state's own outline, by two-digit FIPS code. */
  readonly states: ReadonlyMap<string, string>;
}

/** The atlas's own coordinates, already projected to Albers USA. */
export const WIDTH = 975;
export const HEIGHT = 610;

type Shapes = Topology<{
  counties: GeometryCollection<{ name: string }>;
  states: GeometryCollection<{ name: string }>;
}>;

/** The shape of us-atlas's counties file, checked where it enters as JSON. */
function isShapes(value: unknown): value is Shapes {
  if (typeof value !== "object" || value === null || !("objects" in value)) return false;
  const { objects } = value;
  return (
    typeof objects === "object" && objects !== null && "counties" in objects && "states" in objects
  );
}

async function readAtlas() {
  const response = await fetch(atlasUrl);
  if (!response.ok) throw new Error(`county shapes: HTTP ${String(response.status)}`);
  const shapes: unknown = await response.json();
  if (!isShapes(shapes)) throw new Error("county shapes are not a us-atlas topology");
  const path = geoPath();
  const { counties, states } = shapes.objects;
  return {
    counties: feature(shapes, counties).features.map((f) => ({
      id: String(f.id),
      name: `${f.properties.name}, ${stateOf(String(f.id)).name}`,
      d: path(f) ?? "",
    })),
    borders: path(mesh(shapes, states, (a, b) => a !== b)) ?? "",
    states: new Map(feature(shapes, states).features.map((f) => [String(f.id), path(f) ?? ""])),
  };
}
let atlas: ReturnType<typeof readAtlas> | undefined;

/**
 * QCEW codes that are the same land as an atlas county under another code: renamed (Shannon to
 * Oglala Lakota SD, Wade Hampton to Kusilvak AK), independent cities folded into their county
 * (Bedford city and Clifton Forge VA), and Valdez-Cordova AK, split in two from 2020.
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

/** One year's jobs by atlas id; a county withheld in any of its parts is withheld. */
function byAtlasId(rows: Awaited<ReturnType<typeof loadCounties>>) {
  const jobs = new Map<string, number | "withheld">();
  for (const { code, published } of rows) {
    const id = SAME_LAND[code] ?? code;
    const was = jobs.get(id) ?? 0;
    jobs.set(id, published === null || was === "withheld" ? "withheld" : was + published.jobs);
  }
  return jobs;
}

/** Every atlas county, compared between `from` and the latest year. */
export async function loadComparison(from: From): Promise<Comparison> {
  const national = loadNational();
  const [{ latest: to, rows }, { counties, borders, states }, before, after] = await Promise.all([
    national,
    (atlas ??= readAtlas()),
    loadCounties(from),
    national.then(({ latest }) => loadCounties(latest)),
  ]);
  const total = (year: number) =>
    rows.find((r) => r.level === "total" && r.year === year)?.jobs ?? Number.NaN;
  const [was, now] = [byAtlasId(before), byAtlasId(after)];
  // The atlas's names lack "County" and "city", so they are only for a county with no row of its own.
  const names = new Map([...before, ...after].map((r) => [r.code, r.name]));
  return {
    from,
    to,
    nation: total(to) / total(from) - 1,
    counties: counties.map(({ id, name, d }) => {
      const a: Figure = was.get(id) ?? "absent";
      const b: Figure = now.get(id) ?? "absent";
      const change = typeof a === "number" && typeof b === "number" ? b / a - 1 : undefined;
      return { id, name: names.get(id) ?? name, d, from: a, to: b, change };
    }),
    borders,
    states,
  };
}
