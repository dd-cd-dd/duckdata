import { geoEqualEarth, geoPath } from "d3-geo";
import type { FeatureCollection } from "geojson";
import type { Place } from "./load";
import { ANCHORS } from "./places";

// Where the circles stand. Europe's circles do not fit in Europe, so each is moved off its anchor as
// little as keeps it clear of the others. The layout is made once for each form (wide and narrow) in
// units of a map 1,000 wide, and the chart scales it, so nothing is laid out again as a window is
// resized.

/** A place's circle: the outer one is every LEI, the inner one the current ones. */
export interface Spot {
  readonly place: Place;
  readonly x: number;
  readonly y: number;
  readonly outer: number;
  readonly inner: number;
}
export interface Layout {
  readonly spots: readonly Spot[];
  /** The land, as an SVG path. */
  readonly land: string;
  /** The radius of `n` LEIs, before the floor. */
  readonly radius: (n: number) => number;
}

/**
 * Whether a place is in Europe, by its anchor: west of 32° E, which leaves out Cyprus, Turkey and
 * Russia (anchored in Siberia), and north of 35° N, which leaves out Africa.
 */
export function inEurope(code: string): boolean {
  const [lon, lat] = ANCHORS.get(code) ?? [180, 0];
  return lon > -25 && lon < 32 && lat > 35;
}

export const WIDTH = 1_000;
/**
 * The map's height: Equal Earth, cut off below Cape Horn, with room above the land for the circles
 * that Scandinavia's are pushed up to.
 */
export const HEIGHT = 462;
const HEADROOM = 26;

/**
 * How large circles are, in units: `largest` is the outer radius of the place with most, `floor` the
 * least of any place, `gap` the space between two.
 */
export const FORM = {
  wide: { largest: 38, floor: 2.2, gap: 1 },
  narrow: { largest: 48, floor: 3, gap: 1.2 },
} as const;
export type Form = keyof typeof FORM;

/** Steps in which the circles grow to size, and then settle with nothing pulling them back. */
const GROW = 300;
const SETTLE = 80;
/** The part of the way back to its anchor that a circle is pulled in a step. */
const PULL = 0.04;

export function layOut(places: readonly Place[], land: FeatureCollection, form: Form): Layout {
  const { largest, floor, gap } = FORM[form];
  // Turned 11 degrees, so that the cut falls in the Bering Strait and splits no land but Chukotka.
  const projection = geoEqualEarth().rotate([-11, 0]).fitWidth(WIDTH, { type: "Sphere" });
  const [tx, ty] = projection.translate();
  projection.translate([tx, ty + HEADROOM]);
  const most = Math.max(1, ...places.map((p) => p.total));
  const radius = (n: number): number => largest * Math.sqrt(n / most);

  const nodes = places.flatMap((place) => {
    const anchor = ANCHORS.get(place.code);
    const at = anchor === undefined ? null : projection([anchor[0], anchor[1]]);
    if (at === null) return [];
    const [ax, ay] = at;
    const outer = Math.max(floor, radius(place.total));
    // The inner circle keeps its share of the outer where the outer is enlarged to the floor, or the
    // smallest places would all look lapsed.
    const inner = outer * Math.sqrt(place.current / place.total);
    return [{ place, ax, ay, x: ax, y: ay, outer, inner }];
  });

  // Radii grow from nothing while each circle is pulled to its anchor and pushed off the others, the
  // smaller of a pair moving more: started at full size, the circles of Europe jump over each other
  // and lose their order. No randomness, so the same rows always give the same map.
  for (let step = 1; step <= GROW + SETTLE; step++) {
    const size = Math.min(1, step / GROW);
    if (step <= GROW)
      for (const n of nodes) {
        n.x += (n.ax - n.x) * PULL;
        n.y += (n.ay - n.y) * PULL;
      }
    for (const [i, a] of nodes.entries())
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        if (b === undefined) break;
        const reach = (a.outer + b.outer) * size + gap;
        const [dx, dy] = [b.x - a.x, b.y - a.y];
        if (Math.abs(dx) >= reach || Math.abs(dy) >= reach) continue;
        // Two on one spot have no direction to part in, and are given one.
        const far = Math.max(0.01, Math.hypot(dx, dy));
        if (far >= reach) continue;
        const [ux, uy] = dx === 0 && dy === 0 ? [1, 0] : [dx / far, dy / far];
        const over = reach - far;
        const part = b.outer ** 2 / (a.outer ** 2 + b.outer ** 2);
        a.x -= ux * over * part;
        a.y -= uy * over * part;
        b.x += ux * over * (1 - part);
        b.y += uy * over * (1 - part);
      }
    for (const n of nodes) {
      n.x = Math.max(n.outer + 1, Math.min(WIDTH - n.outer - 1, n.x));
      n.y = Math.max(n.outer + 1, Math.min(HEIGHT - n.outer - 1, n.y));
    }
  }
  projection.clipExtent([
    [0, 0],
    [WIDTH, HEIGHT],
  ]);
  return {
    spots: nodes.map(({ place, x, y, outer, inner }) => ({ place, x, y, outer, inner })),
    land: geoPath(projection)(land) ?? "",
    radius,
  };
}
