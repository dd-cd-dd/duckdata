import { hierarchy, treemap, treemapSquarify } from "d3-hierarchy";
import type { List, Tile } from "./load";

export interface Box {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}
/** One declaration: a client name on one firm's return. */
export interface TileBox extends Box {
  readonly item: Tile;
}
/** A firm's return: a strip for its name where one fits, and a tile a declaration under it. */
export interface FirmBox extends Box {
  readonly list: List;
  readonly strip: boolean;
  readonly tiles: readonly TileBox[];
}

/** A firm that names this many or fewer sits in the one block of the shortest lists. */
export const SMALL = 3;
/** The strip a firm's name takes, and the block's header. */
export const STRIP = 16;
export const HEAD = 18;
/** The narrowest box with a name: six letters or so and the count still fit. */
const NAMED = 64;

/** The box between four edges on whole px, less the `gap` to the next one. */
function boxOf(x0: number, y0: number, x1: number, y1: number, gap: number): Box {
  const [x, y] = [Math.round(x0), Math.round(y0)];
  return {
    x,
    y,
    w: Math.max(0, Math.round(x1) - x - gap),
    h: Math.max(0, Math.round(y1) - y - gap),
  };
}

/**
 * `items` laid in rows over `box`, each with an area in proportion to its `size`: as many rows as
 * make a size of 1 near a square, each holding as near the same total as can be.
 */
function inRows<T>(
  items: readonly T[],
  size: (item: T) => number,
  box: Box,
  gap: number,
): (Box & { readonly item: T })[] {
  const sum = (some: readonly T[]): number => some.reduce((total, item) => total + size(item), 0);
  const all = sum(items);
  const count = Math.max(1, Math.round(Math.sqrt((all * box.h) / Math.max(1, box.w))));
  const rows: T[][] = [];
  let before = 0;
  for (const item of items) {
    const middle = before + size(item) / 2;
    (rows[Math.ceil((middle * count) / all) - 1] ??= []).push(item);
    before += size(item);
  }
  let y = box.y;
  return rows.flatMap((row) => {
    const [top, held] = [y, sum(row)];
    y += ((box.h + gap) * held) / all;
    let x = box.x;
    return row.map((item) => {
      const left = x;
      x += ((box.w + gap) * size(item)) / held;
      return { item, ...boxOf(left, top, x, y, gap) };
    });
  });
}

/**
 * The quarter as a treemap `width` by `height` px, a box a firm with an area in proportion to its
 * declarations, longest list first. The firms that name more than `SMALL` are squarified; the rest
 * share a block under them from `block` down, a header and then rows. A name takes a strip off the
 * top of its box, so tiles under one are a little smaller: it is the box that is to scale.
 */
export function arrange(
  lists: readonly List[],
  width: number,
  height: number,
  narrow: boolean,
): { readonly firms: readonly FirmBox[]; readonly block: number } {
  const gap = narrow ? 2 : 3;
  const size = (list: List): number => list.tiles.length;
  const large = lists.filter((l) => size(l) > SMALL);
  const named = hierarchy<List | readonly List[]>(large, (d) => ("tiles" in d ? undefined : d)).sum(
    (d) => ("tiles" in d ? size(d) : 0),
  );
  const all = lists.reduce((total, l) => total + size(l), 0);
  const tall = ((height - HEAD - 2 * gap) * (named.value ?? 0)) / all;
  const block = Math.round(tall + 2 * gap);
  // Squarified in a frame made narrower and stretched back, so that more boxes are wide enough for
  // a name.
  const wider = narrow ? 1.5 : 1.8;
  const placed = treemap<List | readonly List[]>()
    .tile(treemapSquarify.ratio(1))
    .size([(width + gap) / wider, tall + gap])(named)
    .leaves()
    .flatMap(({ data, x0, y0, x1, y1 }) =>
      "tiles" in data ? [{ item: data, ...boxOf(x0 * wider, y0, x1 * wider, y1, gap) }] : [],
    );
  const under = { x: 0, y: block + HEAD, w: width, h: height - block - HEAD };
  const rest = lists.filter((l) => size(l) <= SMALL);
  return {
    block,
    firms: [...placed, ...inRows(rest, size, under, narrow ? 1 : 2)].map(
      ({ item: list, ...box }) => {
        const edge = size(list) > SMALL ? 2 : 1;
        const tilesFrom = (top: number): TileBox[] =>
          inRows(
            list.tiles,
            () => 1,
            { x: box.x + edge, y: box.y + top, w: box.w - 2 * edge, h: box.h - top - edge },
            1,
          );
        const short = tilesFrom(STRIP + 1);
        // A name is worth its strip only where it leaves the tiles large enough to tell apart.
        const strip = box.w >= NAMED && short.every((t) => Math.min(t.w, t.h) >= (narrow ? 4 : 7));
        return { ...box, list, strip, tiles: strip ? short : tilesFrom(edge) };
      },
    ),
  };
}
