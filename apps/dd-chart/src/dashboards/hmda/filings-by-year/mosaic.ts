import type { Block, Column } from "./model";

// The mosaic's pure geometry: where every block and column sits for a width, and the boxes in
// between two layouts while the chart tweens from one to the other.

export interface Box {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}

/** The space round the plot: the top holds the bracket and the totals, the bottom the years. */
export interface Pad {
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
  readonly left: number;
}

/** A block laid out in its column. */
export interface Placed {
  readonly block: Block;
  readonly column: Column;
  readonly box: Box;
}

/** A column laid out: its full-height box, whose x and w place its labels. */
export interface Placement {
  readonly column: Column;
  readonly key: string;
  readonly box: Box;
}

export interface Layout {
  readonly columns: readonly Placement[];
  /** Every block with something in it, column by column, top to bottom. */
  readonly placed: readonly Placed[];
  /** Every column's and every placed block's box by key: `col:${year}` and the block's key. */
  readonly boxes: ReadonlyMap<string, Box>;
}

export const EMPTY: Layout = { columns: [], placed: [], boxes: new Map() };

/** Gap between columns, in px. */
const GAP = 3;

/** A column's key in `Layout.boxes`. */
export const columnKey = (year: number): string => `col:${String(year)}`;

/**
 * Lay the columns out across `width`: each as wide as its total's share of every total, `GAP`
 * apart, and cut top to bottom into its blocks with a 1 px gap between neighbours. Blocks of 0 are
 * not placed.
 */
export function layout(
  columns: readonly Column[],
  width: number,
  height: number,
  pad: Pad,
): Layout {
  const sum = columns.reduce((s, c) => s + c.total, 0);
  const room = width - pad.left - pad.right - GAP * Math.max(0, columns.length - 1);
  if (sum <= 0 || room <= 0) return EMPTY;
  const [top, plot] = [pad.top, height - pad.top - pad.bottom];
  const placements: Placement[] = [];
  const placed: Placed[] = [];
  const boxes = new Map<string, Box>();
  let x = pad.left;
  for (const column of columns) {
    const w = (column.total / sum) * room;
    const key = columnKey(column.year);
    const box = { x, y: top, w, h: plot };
    placements.push({ column, key, box });
    boxes.set(key, box);
    const drawn = column.blocks.filter((b) => b.share > 0);
    let y = top;
    drawn.forEach((block, i) => {
      const h = block.share * plot;
      const [lo, hi] = [i === 0 ? 0 : 0.5, i === drawn.length - 1 ? 0 : 0.5];
      const blockBox = { x, y: y + lo, w, h: Math.max(0, h - lo - hi) };
      placed.push({ block, column, box: blockBox });
      boxes.set(block.key, blockBox);
      y += h;
    });
    x += w + GAP;
  }
  return { columns: placements, placed, boxes };
}

/**
 * The boxes of `to` at progress `t` from `from`: each moves from where `from` had its key to
 * where `to` puts it. A key `from` lacks grows from a zero-height box at the top of its place;
 * a key only `from` has is gone.
 */
export function interpolate(
  from: ReadonlyMap<string, Box>,
  to: ReadonlyMap<string, Box>,
  t: number,
): ReadonlyMap<string, Box> {
  const out = new Map<string, Box>();
  for (const [key, b] of to) {
    const a = from.get(key) ?? { ...b, h: 0 };
    out.set(key, {
      x: a.x + (b.x - a.x) * t,
      y: a.y + (b.y - a.y) * t,
      w: a.w + (b.w - a.w) * t,
      h: a.h + (b.h - a.h) * t,
    });
  }
  return out;
}
