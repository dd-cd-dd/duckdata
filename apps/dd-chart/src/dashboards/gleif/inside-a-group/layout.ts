import type { Entity } from "./load";

// Where every entity of a group is drawn. One with others under it is a hub; those of its children
// with nothing under them sit round it in a sunflower spiral, and hubs hang from hubs by lines. So
// a hub and its spiral is a disc, a branch of the group is a rigid set of discs, and laying out is
// placing branches round their hub, the largest first: each is turned through 72 angles, slid out
// along each until it is clear, and left where the drawing stays smallest. Last, each spiral is
// turned so that its dots keep off the lines of its hub, as a dot on a line looks strung on it.
// Nothing is random and nothing settles, so the same rows give the same picture. The unit is about
// the space of a dot.

/** What a unit of line, and a line across a disc, cost against a unit of the drawing's height. */
const LINE = 0.35;
const CROSSED = 6;
const GOLDEN = Math.PI * (3 - Math.sqrt(5));
const TURNS = 72;
/** The air between two discs. */
const AIR = 0.35;
/** The radii of the dots, in units. */
export const RADIUS = { head: 0.95, hub: 0.7, leaf: 0.42 } as const;
/** From a hub to its `i`th leaf, and to the edge of the disc of `n`. */
const spiral = (i: number): number => 0.6 * Math.sqrt(i + 1.6) + 0.53;
const reach = (n: number): number => (n === 0 ? 0.8 : spiral(n - 1) + RADIUS.leaf);

export interface Point {
  readonly x: number;
  readonly y: number;
}
interface Circle extends Point {
  readonly r: number;
}
/** A hub with its leaves round it, and the far end of the line it hangs by. */
interface Disc extends Circle {
  readonly hub: Entity;
  readonly from: Point;
}
/** An entity in the drawing, and the middle of the one it hangs from (the head: its own). */
export interface Dot extends Circle {
  readonly entity: Entity;
  readonly from: Point;
  /** Others hang from it. */
  readonly hub: boolean;
  /** Of a hub, the radius out to the edge of its leaves; of a leaf, its own. */
  readonly disc: number;
}
export interface Layout {
  readonly dots: readonly Dot[];
  readonly left: number;
  readonly right: number;
  readonly top: number;
  readonly bottom: number;
}

const bounds = (circles: readonly Circle[]) => ({
  left: Math.min(...circles.map((c) => c.x - c.r)),
  right: Math.max(...circles.map((c) => c.x + c.r)),
  top: Math.min(...circles.map((c) => c.y - c.r)),
  bottom: Math.max(...circles.map((c) => c.y + c.r)),
});

/** A line that carries much of the group is worse to cover than one to a hub of two. */
const weight = ({ hub }: Disc): number => 1 + hub.under / 20;

/** From a point to the nearest of the line from `a` to `b`. */
export function toLine(p: Point, a: Point, b: Point): number {
  const [dx, dy] = [b.x - a.x, b.y - a.y];
  const length = dx * dx + dy * dy;
  const t = length === 0 ? 0 : ((p.x - a.x) * dx + (p.y - a.y) * dy) / length;
  const along = Math.max(0, Math.min(1, t));
  return Math.hypot(p.x - a.x - along * dx, p.y - a.y - along * dy);
}

/** Whether the line from `a` to `b` crosses that from `c` to `d`. */
export function crosses(a: Point, b: Point, c: Point, d: Point): boolean {
  const side = (p: Point, q: Point, r: Point): number =>
    (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x);
  return side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0;
}

/** The discs of a branch, its hub first and at 0,0, with the hub it hangs from away to the left. */
function branch(hub: Entity, aspect: number): readonly Disc[] {
  const origin = { x: 0, y: 0 };
  const leaves = hub.children.filter((c) => c.children.length === 0).length;
  const own: Disc = { ...origin, r: reach(leaves), hub, from: origin };
  const placed = [own];
  const root = hub.above === undefined;
  // The way in stays clear for the line from above.
  const kept: readonly Circle[] = root
    ? []
    : [0.6, 1.8, 3].map((gap) => ({ x: -own.r - gap, y: 0, r: 0.6 }));
  const area = (discs: readonly Disc[]): number => discs.reduce((sum, d) => sum + d.r * d.r, 0);
  const branches = hub.children
    .filter((c) => c.children.length > 0)
    .map((c) => branch(c, aspect))
    .toSorted((a, b) => area(b) - area(a));

  for (const discs of branches) {
    const first = discs[0]?.r ?? 0;
    let best: { readonly cost: number; readonly discs: readonly Disc[] } | undefined;
    // First without a line crossing the leaves of any hub, else with as few that do as can be.
    for (const strict of [true, false]) {
      if (best !== undefined) break;
      for (let turn = 0; turn < TURNS; turn++) {
        const angle = (turn * 2 * Math.PI) / TURNS;
        const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
        const turned = (p: Point): Point => ({
          x: p.x * cos - p.y * sin,
          y: p.x * sin + p.y * cos,
        });
        const still = discs.map((d) => ({ ...d, ...turned(d), from: turned(d.from) }));
        for (let out = own.r + first + 0.4; out < 200; out += 0.5) {
          const to = { x: out * cos, y: out * sin };
          // A line that crosses a disc at this angle still does further out.
          const under = placed.filter((p, i) => i > 0 && toLine(p, origin, to) < p.r + 0.2).length;
          if (strict && under > 0) break;
          const clear = (p: Circle): boolean =>
            still.every((d) => {
              const [dx, dy, r] = [d.x + to.x - p.x, d.y + to.y - p.y, d.r + p.r + AIR];
              return dx * dx + dy * dy >= r * r;
            });
          if (!placed.every(clear) || !kept.every(clear)) continue;
          const moved = still.map((d, i) => ({
            ...d,
            x: d.x + to.x,
            y: d.y + to.y,
            from: i === 0 ? origin : { x: d.from.x + to.x, y: d.from.y + to.y },
          }));
          // The lines there are across the discs of this branch, and its own across those there are.
          let over = 0;
          placed.forEach((p, i) => {
            moved.forEach((d, j) => {
              if (i > 0 && toLine(d, p.from, p) < d.r + 0.1) over += weight(p);
              if (j > 0 && toLine(p, d.from, d) < p.r + 0.1) over += weight(d);
            });
          });
          if (strict && over > 0) continue;
          const box = bounds([...placed, ...moved]);
          const [w, h] = [box.right - box.left, box.bottom - box.top];
          const cost =
            LINE * out +
            CROSSED * (under + over) +
            (root ? Math.max(w / aspect, h) + 0.02 * (w + h) : Math.hypot(w, h));
          if (best === undefined || cost < best.cost - 1e-6) best = { cost, discs: moved };
          // Crossing nothing, or bound to: no better further out.
          if (over === 0) break;
        }
      }
    }
    placed.push(...(best?.discs ?? []));
  }
  return placed;
}

/** The whole group, for a box `aspect` times as wide as it is high. */
export function layout(head: Entity, aspect: number): Layout {
  const discs = branch(head, aspect);
  return {
    ...bounds(discs),
    dots: discs.flatMap((disc): Dot[] => {
      const { x, y, r, hub, from } = disc;
      const leaves = hub.children.filter((c) => c.children.length === 0);
      const at = (i: number, turn: number): Point => ({
        x: x + spiral(i) * Math.cos(turn + i * GOLDEN),
        y: y + spiral(i) * Math.sin(turn + i * GOLDEN),
      });
      const lines = [
        ...(hub.above === undefined ? [] : [{ to: from, heavy: weight(disc) }]),
        ...discs
          .filter((d) => d.hub.above?.entity === hub)
          .map((d) => ({ to: { x: d.x, y: d.y }, heavy: weight(d) })),
      ];
      // From straight on, away from the hub above, so that a chain does not double back.
      const on = hub.above === undefined ? 0 : Math.atan2(y - from.y, x - from.x);
      let best = { turn: on, cost: Infinity };
      for (let step = 0; step < TURNS && best.cost > 0; step++) {
        const turn = on + (step * 2 * Math.PI) / TURNS;
        let cost = 0;
        for (const i of leaves.keys()) {
          const p = at(i, turn);
          for (const { to, heavy } of lines)
            cost += heavy * Math.max(0, RADIUS.leaf + 0.15 - toLine(p, disc, to));
        }
        if (cost < best.cost) best = { turn, cost };
      }
      return [
        ...leaves.map((entity, i) => ({
          entity,
          ...at(i, best.turn),
          r: RADIUS.leaf,
          disc: RADIUS.leaf,
          from: disc,
          hub: false,
        })),
        {
          entity: hub,
          x,
          y,
          r: hub.above === undefined ? RADIUS.head : RADIUS.hub,
          disc: r,
          from,
          hub: true,
        },
      ];
    }),
  };
}
