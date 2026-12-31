import { textWidth } from "../format";
import { crosses, toLine } from "./layout";

interface Line {
  readonly x1: number;
  readonly y1: number;
  readonly x2: number;
  readonly y2: number;
}
/** A name to be placed near its mark, a line of text for each string. */
export interface Wanted {
  readonly id: string;
  readonly lines: readonly string[];
  /** The mark, in px, and how far out from it its own dots reach. */
  readonly x: number;
  readonly y: number;
  readonly r: number;
  /** Of the mark alone. */
  readonly core: number;
  /** Placed even where it must cover something. */
  readonly must: boolean;
}
export interface Placed {
  readonly id: string;
  readonly lines: readonly string[];
  /** The first line's baseline, at the middle of the text. */
  readonly x: number;
  readonly y: number;
  /** From the text to the mark, where it is too far off to be read without one. */
  readonly leader?: Line;
}
interface Box {
  readonly left: number;
  readonly right: number;
  readonly top: number;
  readonly bottom: number;
}
interface Drawing {
  readonly width: number;
  readonly height: number;
  readonly dots: readonly {
    readonly x: number;
    readonly y: number;
    readonly r: number;
    /** It has dots of its own, out to `disc`, so a name beside them would be taken for its own. */
    readonly hub: boolean;
    readonly disc: number;
  }[];
  /** `heavy` is part of the longest chain, which is not to be written over. */
  readonly lines: readonly (Line & { readonly heavy: boolean })[];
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
/** A disc so small that a leader goes to its hub, and not to its edge. */
const SMALL = 48;
/** The furthest a name stands off that may be left out: a long leader looks like a tie. */
const REACH = 50;
/** A name that costs more than this is left out, and is in the tooltip. */
const DEAR = 40;

/**
 * Each name in turn at the cheapest place round its mark: clear of the names before it and inside
 * the drawing, over as few dots and lines as can be, and near. Names are given most telling first,
 * and at most `most` are placed.
 */
export function place(wanted: readonly Wanted[], drawing: Drawing, most: number): Placed[] {
  const taken: Box[] = [];
  const placed: Placed[] = [];
  for (const { id, lines, x, y, r, core, must } of wanted) {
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
        const [cx, cy] = [x + cos * (r + gap + w / 2), y + sin * (r + gap + h / 2)];
        const box = { left: cx - w / 2, right: cx + w / 2, top: cy - h / 2, bottom: cy + h / 2 };
        if (box.left < 0 || box.top < 0) continue;
        if (box.right > drawing.width || box.bottom > drawing.height) continue;
        if (
          taken.some(
            (t) =>
              box.left < t.right + 6 &&
              box.right > t.left - 6 &&
              box.top < t.bottom + 2 &&
              box.bottom > t.top - 2,
          )
        )
          continue;
        const near = {
          x: Math.max(box.left, Math.min(box.right, x)),
          y: Math.max(box.top, Math.min(box.bottom, y)),
        };
        const off = Math.hypot(near.x - x, near.y - y);
        // To the edge of a large disc and not through its dots, but always to the head itself.
        const short = (must || r < SMALL ? core : 0.88 * r) / Math.max(off, 1);
        const to = { x: x + (near.x - x) * short, y: y + (near.y - y) * short };
        // The head's is pointed at from any distance, but across a disc that is plainly its own.
        const far = off - r > FAR || (must && r < 120 && off - core > FAR);
        let cost = (off - r) * COST.px + (sin > 0.5 ? 1 : 0);
        for (const d of drawing.dots) {
          const [nx, ny] = [
            Math.max(box.left, Math.min(box.right, d.x)),
            Math.max(box.top + 2, Math.min(box.bottom - 2, d.y)),
          ];
          const apart = Math.hypot(nx - d.x, ny - d.y) - d.r;
          const same = d.x === x && d.y === y;
          if (apart < 1) cost += COST.dot;
          else if (d.hub && !same && apart + d.r - d.disc < Math.min(10, off - r))
            cost += must ? COST.besideLed : COST.beside;
          else if (far && !same && toLine(d, near, to) < d.r + 1) cost += COST.crossed;
        }
        // Looked at every 6 px or so, which is enough to see a line pass under a name.
        const over = (l: Line, b: Box): boolean => {
          const steps = Math.ceil(Math.hypot(l.x2 - l.x1, l.y2 - l.y1) / 6);
          for (let s = 0; s <= steps; s++) {
            const px = l.x1 + ((l.x2 - l.x1) * s) / steps;
            const py = l.y1 + ((l.y2 - l.y1) * s) / steps;
            if (px > b.left && px < b.right && py > b.top && py < b.bottom) return true;
          }
          return false;
        };
        const leader = far ? { x1: near.x, y1: near.y, x2: to.x, y2: to.y } : undefined;
        const along = (t: number) => ({
          x: near.x + (to.x - near.x) * t,
          y: near.y + (to.y - near.y) * t,
        });
        for (const l of drawing.lines) {
          const [a, b] = [
            { x: l.x1, y: l.y1 },
            { x: l.x2, y: l.y2 },
          ];
          if (over(l, box)) cost += l.heavy ? COST.heavy : COST.line;
          if (leader === undefined) continue;
          if (toLine(along(0.5), a, b) < 4 && toLine(along(0.8), a, b) < 4) cost += COST.along;
          if (l.heavy && crosses(near, along(0.8), a, b)) cost += COST.crosses;
        }
        for (const p of placed)
          if (p.leader !== undefined && over(p.leader, box)) cost += COST.heavy;
        if (leader !== undefined) for (const t of taken) if (over(leader, t)) cost += COST.dot;
        if (best === undefined || cost < best.cost - 1e-6)
          best = {
            cost,
            box,
            leader,
          };
      }
    }
    if (best === undefined || (best.cost > DEAR && !must)) continue;
    const { box, leader } = best;
    taken.push(box);
    placed.push({
      id,
      lines,
      x: (box.left + box.right) / 2,
      y: box.top + 11,
      ...(leader === undefined ? {} : { leader }),
    });
  }
  return placed;
}
