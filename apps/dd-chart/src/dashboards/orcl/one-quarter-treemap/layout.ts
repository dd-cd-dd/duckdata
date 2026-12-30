import { hierarchy, treemap, treemapSquarify, type HierarchyRectangularNode } from "d3-hierarchy";
import { formatCount, plural, textWidth } from "../format";
import type { List, Quarter, Tile } from "./load";

export interface Box {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}
/** One declaration: a client name on one firm's return. */
export interface TileBox extends Box {
  readonly tile: Tile;
}
/** A firm's return: a strip for its name where one fits, and a tile a declaration under it. */
export interface FirmBox extends Box {
  readonly list: List;
  /** Whether the box has a strip on top, for its name. */
  readonly strip: boolean;
  /** The short name, cut to the box; "" where too little of it would fit. */
  readonly label: string;
  /** Whether the number of its names is written after it: where the name leaves it room. */
  readonly counted: boolean;
  /** Whether it sits in the block of the shortest lists. */
  readonly small: boolean;
  readonly tiles: readonly TileBox[];
}
/** The block of the firms that name `SMALL` or fewer: a header, and a box a firm under it. */
export interface BlockBox extends Box {
  readonly label: string;
  /** What fits after the label: how many firms and names it holds. */
  readonly counts: string;
}
export interface Layout {
  readonly firms: readonly FirmBox[];
  readonly block: BlockBox | undefined;
}

type Datum =
  | { readonly kind: "quarter"; readonly children: readonly Datum[] }
  | { readonly kind: "group"; readonly small: boolean; readonly children: readonly Datum[] }
  | { readonly kind: "firm"; readonly list: List; readonly small: boolean }
  | { readonly kind: "tile"; readonly tile: Tile };
type Node = HierarchyRectangularNode<Datum>;

/** A firm that names this many or fewer sits in the one block of the shortest lists. */
export const SMALL = 3;
/** The strip a firm's one-line label takes, and the block's header. */
export const STRIP = 16;
export const HEAD = 18;
/** A label's inset from the left of its box, and the room between a firm's name and its count. */
export const INSET = 4;
const COUNT_GAP = 4;
/**
 * A box has a label only where the tiles under it stay this many px on their shorter side and no
 * more than this many times as long as they are wide, or the other way round.
 */
const SHORTEST = 7;
const SHORTEST_NARROW = 4;
const LONGEST = 2.5;
/** A firm's outline and the gap inside it; Policy Connect's outline is a pixel thicker. */
const EDGE = 2;
/** A small firm's outline alone: its tiles touch it. */
const THIN = 1;
/**
 * How much wider than tall the boxes are made, so that more of them have room for a name: they are
 * squarified to squares in a frame this much narrower, and stretched back.
 */
const WIDER = 1.8;
const WIDER_NARROW = 1.5;
const squarify = treemapSquarify.ratio(1);
/** The room between one small firm and the next, along a row and from row to row. */
const BETWEEN = 2;
const BETWEEN_NARROW = 1;
/**
 * A name cut inside a word still says whose it is when this many letters of it are left: the count
 * is written after it wherever that many fit beside the count.
 */
const LETTERS = 6;

/**
 * `text` cut to `room` px with an ellipsis: anywhere when `LETTERS` of it or more are left, else
 * after a whole word that is an abbreviation ("FTI…", "5654…"), and "" when not even that fits.
 */
function cut(text: string, room: number): string {
  if (textWidth(text) <= room) return text;
  const fits = (letters: number): boolean =>
    textWidth(`${text.slice(0, letters).trimEnd()}…`) <= room;
  let keep = Math.min(text.length - 1, Math.floor((text.length * room) / textWidth(text)));
  while (keep > 0 && !fits(keep)) keep--;
  if (keep >= LETTERS) return `${text.slice(0, keep).trimEnd()}…`;
  const words = text.slice(0, text.lastIndexOf(" ", keep) + 1).trimEnd();
  return /^[\p{Lu}\p{N}]{3,}$/u.test(words) ? `${words}…` : "";
}

/** How many rows `n` tiles of equal area take in a box `w` by `h`, for tiles as square as can be. */
const rowsOf = (n: number, w: number, h: number): number =>
  Math.max(1, Math.min(n, Math.round(Math.sqrt((n * h) / Math.max(1, w)))));

/**
 * How many rows the firms of the block take in `w` by `h` px, for tiles as square as can be: the
 * tile of a firm of one name is its share of a row less `lost` px, the firm's outline and the room
 * to the next, each way.
 */
function rowsOfBlock(names: number, w: number, h: number, lost: number): number {
  let [best, off] = [1, Infinity];
  for (let rows = 1; rows <= names; rows++) {
    const [across, down] = [(w * rows) / names - lost, h / rows - lost];
    if (down < 1) break;
    const from = Math.abs(Math.log(Math.max(1, across) / down));
    if (from < off) [best, off] = [rows, from];
  }
  return best;
}

/**
 * The quarter as a treemap `width` by `height` px. The firms that name more than `SMALL` are
 * squarified (d3's, in a frame made narrower and stretched back, so that the boxes come out wider
 * than tall), a box each whose area is the number of its declarations, longest list first. The rest
 * share one block under them, as tall as their share of the declarations, cut into rows of as near
 * the same number of declarations as can be, and each row into its firms: a box each to the same
 * scale, a run of one to three tiles. Inside a box a tile is a declaration, longest-standing first,
 * in rows of as near the same count as can be, so every tile of a box has the same area. A firm's
 * label takes a strip off the top of its box, so tiles under a label are a little smaller than tiles
 * without: it is the box that is to scale.
 */
export function arrange(quarter: Quarter, width: number, height: number, narrow: boolean): Layout {
  const gap = narrow ? 2 : 3;
  const between = narrow ? BETWEEN_NARROW : BETWEEN;
  const group = (small: boolean): Datum[] => {
    const lists = quarter.lists.filter((l) => l.tiles.length <= SMALL === small);
    return lists.length === 0
      ? []
      : [{ kind: "group", small, children: lists.map((list) => ({ kind: "firm", list, small })) }];
  };
  const root = hierarchy<Datum>(
    { kind: "quarter", children: [...group(false), ...group(true)] },
    (d): Datum[] | undefined =>
      d.kind === "tile"
        ? undefined
        : d.kind === "firm"
          ? d.list.tiles.map((tile) => ({ kind: "tile", tile }))
          : [...d.children],
  ).sum((d) => (d.kind === "tile" ? 1 : 0));

  // d3 asks for a node's top padding once the node itself is placed, so the label is fitted to the
  // box there and kept for the drawing.
  const labels = new Map<
    string,
    { readonly strip: boolean; readonly label: string; readonly counted: boolean }
  >();
  const edge = (node: Node): number =>
    node.data.kind !== "firm"
      ? 0
      : node.data.small
        ? THIN
        : node.data.list.policyConnect
          ? EDGE + 1
          : EDGE;
  const top = (node: Node): number => {
    if (node.data.kind === "group") return node.data.small ? HEAD : 0;
    if (node.data.kind !== "firm" || node.data.small) return edge(node);
    const { list } = node.data;
    const [w, h] = [node.x1 - node.x0, node.y1 - node.y0];
    // The count is drawn semibold, a little wider than it measures. It is worth more than the last
    // letters of a name that is cut anyway: it is left out only where the name beside it would be
    // cut to less than `LETTERS`, and the name alone would keep more.
    const room = w - 2 * INSET - 2;
    const count = textWidth(formatCount(list.tiles.length)) * 1.1;
    const beside = cut(list.firm.short, room - count - COUNT_GAP);
    const alone = cut(list.firm.short, room);
    const counted =
      beside !== "" && (beside === alone || beside.replace(/…$/u, "").length >= LETTERS);
    const label = counted ? beside : alone;
    // What the strip would leave each tile, a pixel of gap aside.
    const n = list.tiles.length;
    const [tw, th] = [w - 2 * edge(node), h - STRIP - 1 - edge(node)];
    const rows = rowsOf(n, tw, th);
    const [across, down] = [tw / Math.ceil(n / rows) - 1, th / rows - 1];
    const strip =
      label !== "" &&
      Math.min(across, down) >= (narrow ? SHORTEST_NARROW : SHORTEST) &&
      Math.max(across, down) <= LONGEST * Math.min(across, down);
    labels.set(list.firm.id, { strip, label: strip ? label : "", counted });
    return strip ? STRIP + 1 : edge(node);
  };
  const headed = (node: Node): boolean => node.data.kind === "group" && node.data.small;
  const tile = (node: Node, x0: number, y0: number, x1: number, y1: number): void => {
    if (node.data.kind === "quarter") {
      // The two groups one over the other, each as tall as its share of the declarations once the
      // block's header and the room over it are set aside: those are a label, not area.
      const groups = node.children ?? [];
      const apart = groups.length > 1 ? 2 * gap : 0;
      const spare = apart + (groups.some(headed) ? HEAD : 0);
      const each = Math.max(0, y1 - y0 - spare) / Math.max(1, node.value ?? 1);
      let y = y0;
      for (const group of groups) {
        [group.x0, group.x1, group.y0] = [x0, x1, y];
        y += each * (group.value ?? 0) + (headed(group) ? HEAD : 0);
        group.y1 = y;
        y += apart;
      }
    } else if (node.data.kind === "group" && !node.data.small) {
      const wider = narrow ? WIDER_NARROW : WIDER;
      squarify(node, x0 / wider, y0, x1 / wider, y1);
      for (const firm of node.children ?? []) {
        firm.x0 *= wider;
        firm.x1 *= wider;
      }
    } else if (node.data.kind === "group") {
      // The block is a treemap too: rows of as near the same number of declarations as can be, each
      // as tall as its share of them, and in a row each firm as wide as its share of the row.
      const firms = node.children ?? [];
      const names = Math.max(1, node.value ?? 1);
      const rows = rowsOfBlock(names, x1 - x0, y1 - y0, between + 2 * THIN);
      let before = 0;
      const rowOf = firms.map((firm) => {
        const middle = before + (firm.value ?? 0) / 2;
        before += firm.value ?? 0;
        return Math.min(rows - 1, Math.floor((middle * rows) / names));
      });
      const inRow = Array.from({ length: rows }, (_, row) =>
        firms.reduce((sum, firm, i) => sum + (rowOf[i] === row ? (firm.value ?? 0) : 0), 0),
      );
      let [x, y, last] = [x0, y0, 0];
      firms.forEach((firm, i) => {
        const row = rowOf[i] ?? 0;
        const held = Math.max(1, inRow[row] ?? 1);
        if (row !== last) {
          for (let r = last; r < row; r++) y += ((y1 - y0) * (inRow[r] ?? 0)) / names;
          [x, last] = [x0, row];
        }
        [firm.x0, firm.y0] = [x, y];
        x += ((x1 - x0) * (firm.value ?? 0)) / held;
        [firm.x1, firm.y1] = [x, y + ((y1 - y0) * held) / names];
      });
    } else {
      // A firm's own tiles go in rows of as near the same count as can be, each row as tall as its
      // share of them: every tile the same area, and near enough a grid to count.
      const tiles = node.children ?? [];
      const n = tiles.length;
      const rows = rowsOf(n, x1 - x0, y1 - y0);
      tiles.forEach((leaf, i) => {
        const row = Math.floor((i * rows) / n);
        const [from, to] = [Math.ceil((row * n) / rows), Math.ceil(((row + 1) * n) / rows)];
        leaf.x0 = x0 + ((x1 - x0) * (i - from)) / (to - from);
        leaf.x1 = x0 + ((x1 - x0) * (i - from + 1)) / (to - from);
        leaf.y0 = y0 + ((y1 - y0) * from) / n;
        leaf.y1 = y0 + ((y1 - y0) * to) / n;
      });
    }
  };
  const placed = treemap<Datum>()
    .tile(tile)
    .size([width, height])
    .round(true)
    .paddingInner((node) =>
      node.data.kind === "firm"
        ? 1
        : node.data.kind === "group"
          ? node.data.small
            ? between
            : gap
          : 0,
    )
    .paddingTop(top)
    .paddingLeft(edge)
    .paddingRight(edge)
    .paddingBottom(edge)(root)
    .descendants();

  const box = (node: Node): Box => ({
    x: node.x0,
    y: node.y0,
    w: Math.max(0, node.x1 - node.x0),
    h: Math.max(0, node.y1 - node.y0),
  });
  const block = placed.find((node) => node.data.kind === "group" && node.data.small);
  const label = `Firms naming 1 to ${String(SMALL)}`;
  const counts = `${plural(block?.children?.length ?? 0, "firm")}, ${plural(block?.value ?? 0, "name")}`;
  return {
    block:
      block === undefined
        ? undefined
        : {
            ...box(block),
            label,
            counts: textWidth(`${label} ${counts}`) * 1.1 <= block.x1 - block.x0 ? counts : "",
          },
    firms: placed.flatMap((node): FirmBox[] =>
      node.data.kind !== "firm"
        ? []
        : [
            {
              ...box(node),
              list: node.data.list,
              small: node.data.small,
              strip: labels.get(node.data.list.firm.id)?.strip ?? false,
              label: labels.get(node.data.list.firm.id)?.label ?? "",
              counted: labels.get(node.data.list.firm.id)?.counted ?? false,
              tiles: (node.children ?? []).flatMap((leaf): TileBox[] =>
                leaf.data.kind === "tile" ? [{ ...box(leaf), tile: leaf.data.tile }] : [],
              ),
            },
          ],
    ),
  };
}

/** Every tile of a client name, in whichever boxes it sits. */
export function byName(firms: readonly FirmBox[]): ReadonlyMap<string, readonly TileBox[]> {
  const of = new Map<string, TileBox[]>();
  for (const f of firms)
    for (const t of f.tiles) of.set(t.tile.name, [...(of.get(t.tile.name) ?? []), t]);
  return of;
}
