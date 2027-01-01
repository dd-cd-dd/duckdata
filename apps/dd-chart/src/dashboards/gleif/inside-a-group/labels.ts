import { textWidth } from "../format";
import { crosses, toLine, type Dot, type Point } from "./layout";

/** A name for a dot, a line of text for each string. */
export interface Wanted {
  readonly dot: Dot;
  readonly lines: readonly string[];
  /** Placed even where it must cover something. */
  readonly must: boolean;
}
/** Where it goes: the first line's baseline, at the middle of the text. */
interface Placed extends Point {
  readonly lines: readonly string[];
  /** From the text to the dot, where it is too far off to be read without one. */
  readonly leader: { readonly from: Point; readonly to: Point } | undefined;
}
interface Box {
  readonly left: number;
  readonly right: number;
  readonly top: number;
  readonly bottom: number;
}

const LEADING = 14;
/** How far off a name stands in px, the directions tried, and from where on it takes a leader. */
const GAPS = [3, 10, 20, 32, 46, 62, 80, 100, 125, 150];
const DIRECTIONS = 24;
const FAR = 12;
/**
 * What a covered dot or line, a leader laid along a line or across the longest chain, a dot under
 * the leader and another hub close by cost, against a px of distance.
 */
const COST = {
  dot: 40,
  line: 7,
  heavy: 120,
  along: 25,
  crosses: 30,
  crossed: 8,
  beside: 45,
  /** The same of a name that is placed whatever it costs: its leader says whose it is. */
  besideLed: 16,
  px: 0.45,
} as const;
/** The furthest a name stands off that may be left out: a long leader looks like a tie. */
const REACH = 50;
/** A name that costs more than this is left out, and is in the tooltip. */
const DEAR = 40;

const between = (a: Point, b: Point, t: number): Point => ({
  x: a.x + (b.x - a.x) * t,
  y: a.y + (b.y - a.y) * t,
});
/** Whether the line from `a` to `b` passes under a name: looked at every 6 px or so. */
function passes(a: Point, b: Point, { left, right, top, bottom }: Box): boolean {
  const steps = Math.ceil(Math.hypot(b.x - a.x, b.y - a.y) / 6);
  for (let s = 0; s <= steps; s++) {
    const { x, y } = between(a, b, s / Math.max(steps, 1));
    if (x > left && x < right && y > top && y < bottom) return true;
  }
  return false;
}

/**
 * Each name in turn at the cheapest place round its dot: clear of the names before it and inside
 * the drawing, over as few dots and lines as can be, and near. Names are given most telling first,
 * and at most `most` are placed. `chain` is the longest one, which is not to be written over.
 */
export function place(
  wanted: readonly Wanted[],
  {
    dots,
    chain,
    width,
    height,
  }: {
    readonly dots: readonly Dot[];
    readonly chain: readonly Dot[];
    readonly width: number;
    readonly height: number;
  },
  most: number,
): Placed[] {
  const hubs = dots.filter((d) => d.hub);
  const taken: Box[] = [];
  const placed: Placed[] = [];
  for (const { dot, lines, must } of wanted) {
    if (placed.length >= most) break;
    const [w, h] = [Math.max(...lines.map(textWidth)) + 4, lines.length * LEADING];
    let best:
      | { readonly cost: number; readonly box: Box; readonly leader: Placed["leader"] }
      | undefined;
    for (const gap of GAPS) {
      if (gap > REACH && !must) break;
      for (let i = 0; i < DIRECTIONS; i++) {
        // From straight up, so that a tie is won by the place above.
        const angle = (i * 2 * Math.PI) / DIRECTIONS - Math.PI / 2;
        const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
        const cx = dot.x + cos * (dot.disc + gap + w / 2);
        const cy = dot.y + sin * (dot.disc + gap + h / 2);
        const box = { left: cx - w / 2, right: cx + w / 2, top: cy - h / 2, bottom: cy + h / 2 };
        if (box.left < 0 || box.top < 0 || box.right > width || box.bottom > height) continue;
        const clash = taken.some(
          (t) =>
            box.left < t.right + 6 &&
            box.right > t.left - 6 &&
            box.top < t.bottom + 2 &&
            box.bottom > t.top - 2,
        );
        if (clash) continue;
        /** The point of the text nearest a dot. */
        const nearest = (d: Point, inset = 0): Point => ({
          x: Math.max(box.left, Math.min(box.right, d.x)),
          y: Math.max(box.top + inset, Math.min(box.bottom - inset, d.y)),
        });
        const from = nearest(dot);
        const off = Math.hypot(from.x - dot.x, from.y - dot.y);
        const to = between(dot, from, dot.r / Math.max(off, 1));
        const far = off - dot.disc > FAR || (must && off - dot.r > FAR);
        let cost = (off - dot.disc) * COST.px + (sin > 0.5 ? 1 : 0);
        for (const d of dots) {
          const near = nearest(d, 2);
          const apart = Math.hypot(near.x - d.x, near.y - d.y);
          if (apart < d.r + 1) cost += COST.dot;
          else if (d === dot) continue;
          else if (d.hub && apart - d.disc < Math.min(10, off - dot.disc))
            cost += must ? COST.besideLed : COST.beside;
          else if (far && toLine(d, from, to) < d.r + 1) cost += COST.crossed;
        }
        const [middle, end] = [between(from, to, 0.5), between(from, to, 0.8)];
        for (const d of hubs) {
          const heavy = chain.includes(d);
          if (passes(d.from, d, box)) cost += heavy ? COST.heavy : COST.line;
          if (!far) continue;
          if (toLine(middle, d.from, d) < 4 && toLine(end, d.from, d) < 4) cost += COST.along;
          if (heavy && crosses(from, end, d.from, d)) cost += COST.crosses;
        }
        for (const { leader } of placed)
          if (leader !== undefined && passes(leader.from, leader.to, box)) cost += COST.heavy;
        if (far) for (const t of taken) if (passes(from, to, t)) cost += COST.dot;
        if (best === undefined || cost < best.cost - 1e-6)
          best = { cost, box, leader: far ? { from, to } : undefined };
      }
    }
    if (best === undefined || (best.cost > DEAR && !must)) continue;
    const { box, leader } = best;
    taken.push(box);
    placed.push({ lines, x: (box.left + box.right) / 2, y: box.top + 11, leader });
  }
  return placed;
}
