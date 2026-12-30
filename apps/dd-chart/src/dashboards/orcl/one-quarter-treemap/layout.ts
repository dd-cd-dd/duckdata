import { hierarchy, treemap, treemapSquarify, type HierarchyRectangularNode } from "d3-hierarchy";
import { formatCount, formatShare, plural, textWidth } from "../format";
import { AREAS, AREA_ORDER, type Area, type Firm, type Quarter, type Tile } from "./load";

/** How the firms are grouped: not at all, or by where their register address is. */
export type Grouping = "none" | "area";

export interface Box {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}
/** One client name on one return. */
export interface TileBox extends Box {
  readonly tile: Tile;
  readonly firm: Firm;
}
/** A firm's list: a strip for its label where one fits, and a tile a name under it. */
export interface FirmBox extends Box {
  readonly firm: Firm;
  /** Whether the box has a strip on top, with the number of its names in it. */
  readonly strip: boolean;
  /** The short name before that number, cut to the box; "" where too little of it would fit. */
  readonly label: string;
  /** Under the label, what the list is, a line each: Policy Connect's alone, where it fits. */
  readonly note: readonly string[];
  readonly tiles: readonly TileBox[];
}
/** London or elsewhere, when the firms are grouped: a border and a header. */
export interface AreaBox extends Box {
  readonly area: Area;
  /** The header's two parts: the name, and the counts that fit beside it. */
  readonly label: string;
  readonly counts: string;
}
export interface Layout {
  readonly areas: readonly AreaBox[];
  readonly firms: readonly FirmBox[];
  /** One line around the ten longest lists, as SVG path data, to be clipped to their boxes. */
  readonly ring: string;
}

type Datum =
  | { readonly kind: "quarter"; readonly children: readonly Datum[] }
  | { readonly kind: "area"; readonly area: Area; readonly children: readonly Datum[] }
  | { readonly kind: "firm"; readonly firm: Firm }
  | { readonly kind: "tile"; readonly firm: Firm; readonly tile: Tile };
type Node = HierarchyRectangularNode<Datum>;

/** A line of label text, baseline to baseline, and the strip a firm's one-line label takes. */
export const LINE = 13;
export const STRIP = 16;
/** A label's inset from the left of its box, and the room between a firm's name and its count. */
export const INSET = 4;
export const COUNT_GAP = 4;
/** An area's header, and the room between its border and its firms. */
export const AREA_HEAD = 22;
const AREA_PAD = 5;
/** A label may take this much of its firm's box and no more, so the tiles keep most of the area. */
const MOST = 0.3;
/** The width of the line around the ten longest lists. */
export const RING = 2;
/** What Policy Connect's box says of its list. */
const MEMBERS = "by inference, the paying members of its parliamentary groups";

/** A name cut inside a word still says whose it is when this many letters of it are left. */
const LETTERS = 8;

/**
 * `text` cut to `room` px with an ellipsis: anywhere when `LETTERS` of it or more are left, else
 * after a whole word ("FTI…"), and "" when its first word does not fit or is two letters ("BB…").
 */
function cut(text: string, room: number): string {
  if (textWidth(text) <= room) return text;
  const fits = (letters: number): boolean =>
    textWidth(`${text.slice(0, letters).trimEnd()}…`) <= room;
  let keep = Math.min(text.length - 1, Math.floor((text.length * room) / textWidth(text)));
  while (keep > 0 && !fits(keep)) keep--;
  if (keep >= LETTERS) return `${text.slice(0, keep).trimEnd()}…`;
  const words = text.slice(0, text.lastIndexOf(" ", keep) + 1).replace(/[^\p{L}\p{N})]+$/u, "");
  return words.length < 3 ? "" : `${words}…`;
}

/** A share of the quarter: two decimals under 1%, so one name of 1,357 is "0.07%". */
export const share = (part: number, total: number): string =>
  part > 0 && part * 100 < total
    ? `${((part / total) * 100).toFixed(2)}%`
    : formatShare(part, total);

/**
 * The outline of `boxes` taken together, as SVG path data: the edges no neighbour shares, where a
 * neighbour is a box `2 × grow` px away, and each drawn `inset` px inside its own box, so that the
 * line lies on the boxes' fill and not in the gap, where a dark background would swallow it. The
 * ends overshoot into the gaps: clip the path to the boxes.
 */
function outline(boxes: readonly Box[], grow: number, inset: number): string {
  type Edge = readonly [at: number, from: number, to: number, side: 1 | -1];
  // The parts of the edges on one line that have a box on one side only, moved into that box.
  const bare = (edges: readonly Edge[]): readonly (readonly [number, number, number])[] =>
    [...new Set(edges.map(([at]) => at))].flatMap((at) => {
      const on = edges.filter((e) => e[0] === at);
      const stops = [...new Set(on.flatMap(([, from, to]) => [from, to]))].toSorted(
        (a, b) => a - b,
      );
      return stops.slice(1).flatMap((to, i): (readonly [number, number, number])[] => {
        const from = stops[i] ?? to;
        const sides = on
          .filter((e) => e[1] <= from && e[2] >= to)
          .reduce((net, e) => net + e[3], 0);
        return sides === 0 ? [] : [[at + Math.sign(sides) * (grow + inset), from, to]];
      });
    });
  const grown = boxes.map((b) => ({
    x0: b.x - grow,
    y0: b.y - grow,
    x1: b.x + b.w + grow,
    y1: b.y + b.h + grow,
  }));
  return [
    ...bare(
      grown.flatMap((b): Edge[] => [
        [b.x0, b.y0, b.y1, 1],
        [b.x1, b.y0, b.y1, -1],
      ]),
    ).map(([at, from, to]) => `M${String(at)},${String(from)}V${String(to)}`),
    ...bare(
      grown.flatMap((b): Edge[] => [
        [b.y0, b.x0, b.x1, 1],
        [b.y1, b.x0, b.x1, -1],
      ]),
    ).map(([at, from, to]) => `M${String(from)},${String(at)}H${String(to)}`),
  ].join("");
}

/**
 * Where a tooltip `tip` goes in a `frame`, `gap` px off the box it describes: to its right, else
 * its left, else below it, else above, whichever of those fits and hides the fewest of `keep`
 * (the other tiles of a shared name). On a frame too narrow for a side it lands below or above,
 * so the tile stays in view.
 */
export function place(
  anchor: Box,
  gap: number,
  tip: { readonly w: number; readonly h: number },
  frame: { readonly w: number; readonly h: number },
  keep: readonly Box[],
): { readonly x: number; readonly y: number } {
  const within = (at: number, size: number, room: number): number =>
    Math.max(0, Math.min(room - size, at));
  const level = within(anchor.y + anchor.h / 2 - tip.h / 2, tip.h, frame.h);
  const centred = within(anchor.x + anchor.w / 2 - tip.w / 2, tip.w, frame.w);
  const spots = [
    { x: anchor.x + anchor.w + gap, y: level },
    { x: anchor.x - gap - tip.w, y: level },
    { x: centred, y: anchor.y + anchor.h + gap },
    { x: centred, y: anchor.y - gap - tip.h },
  ].filter((s) => s.x >= 0 && s.y >= 0 && s.x + tip.w <= frame.w && s.y + tip.h <= frame.h);
  const hidden = (s: { readonly x: number; readonly y: number }): number =>
    keep.filter((b) => b.x < s.x + tip.w && b.x + b.w > s.x && b.y < s.y + tip.h && b.y + b.h > s.y)
      .length;
  // toSorted is stable, so the first of the least hiding wins; none fits a frame smaller than the
  // tooltip, which then covers what it must.
  return (
    spots.toSorted((a, b) => hidden(a) - hidden(b))[0] ?? {
      x: centred,
      y: within(anchor.y + anchor.h + gap, tip.h, frame.h),
    }
  );
}

/** `text` broken at spaces into lines of `room` px; none when a word alone is wider. */
function wrap(text: string, room: number): readonly string[] {
  const lines: string[] = [];
  for (const word of text.split(" ")) {
    const last = lines.at(-1);
    if (textWidth(word) > room) return [];
    if (last !== undefined && textWidth(`${last} ${word}`) <= room)
      lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines;
}

/**
 * The quarter as a squarified treemap `width` by `height` px: a box a firm, its area the number of
 * client names it declared, largest first, and inside it a tile a name, in rows. Grouped, the firms sit in
 * two bordered boxes, London and elsewhere. A firm's label takes a strip off the top of its box, so
 * tiles under a label are a little smaller than tiles without: it is the box that is to scale. A
 * wide map labels every box tall enough to spare the strip; a `narrow` one labels the ten longest
 * lists and no others, whatever their height, so that the labels it has are those of the largest.
 */
export function arrange(
  quarter: Quarter,
  grouping: Grouping,
  width: number,
  height: number,
  narrow: boolean,
): Layout {
  const gap = narrow ? 2 : 3;
  const firms = (area?: Area): Datum[] =>
    quarter.firms
      .filter((f) => area === undefined || f.area === area)
      .map((firm) => ({ kind: "firm", firm }));
  const root = hierarchy<Datum>(
    {
      kind: "quarter",
      children:
        grouping === "none"
          ? firms()
          : AREA_ORDER.map((area) => ({ kind: "area", area, children: firms(area) })),
    },
    (d): Datum[] | undefined =>
      d.kind === "tile"
        ? undefined
        : d.kind === "firm"
          ? d.firm.tiles.map((tile) => ({ kind: "tile", firm: d.firm, tile }))
          : [...d.children],
  ).sum((d) => (d.kind === "tile" ? 1 : 0));

  // d3 asks for a node's top padding once the node itself is placed, so the label is fitted to the
  // box there and kept for the drawing.
  const labels = new Map<
    string,
    { readonly strip: boolean; readonly label: string; readonly note: readonly string[] }
  >();
  const top = (node: Node): number => {
    if (node.data.kind === "area") return AREA_HEAD;
    if (node.data.kind !== "firm") return 0;
    const { firm } = node.data;
    const [w, h] = [node.x1 - node.x0, node.y1 - node.y0];
    // The count is drawn semibold, a little wider than it measures.
    const count = textWidth(formatCount(firm.tiles.length)) * 1.1;
    const strip = (narrow ? firm.top : h * MOST >= STRIP) && count <= w - 2 * INSET;
    const label = strip ? cut(firm.short, w - 2 * INSET - count - COUNT_GAP) : "";
    const lines = firm.members && label !== "" ? wrap(MEMBERS, w - 2 * INSET) : [];
    const note = h * MOST >= STRIP + lines.length * LINE + 2 ? lines : [];
    labels.set(firm.id, { strip, label, note });
    return strip ? STRIP + (note.length > 0 ? note.length * LINE + 2 : 0) : 1;
  };
  const edge = (node: Node): number =>
    node.data.kind === "area" ? AREA_PAD : node.data.kind === "firm" ? 1 : 0;
  // The firms are squarified. A firm's own tiles go in rows of as near the same count as can be,
  // each row as tall as its share of them: every tile the same area, and near enough a grid to count.
  // A wide map's boxes lean to the golden ratio, which leaves room for names; a narrow one's are
  // as square as can be, so that a box of one name is not a sliver under a finger.
  const squarify = narrow ? treemapSquarify.ratio(1) : treemapSquarify;
  const tile = (node: Node, x0: number, y0: number, x1: number, y1: number): void => {
    if (node.data.kind !== "firm") {
      squarify(node, x0, y0, x1, y1);
      return;
    }
    const tiles = node.children ?? [];
    const n = tiles.length;
    const rows = Math.max(
      1,
      Math.min(n, Math.round(Math.sqrt((n * (y1 - y0)) / Math.max(1, x1 - x0)))),
    );
    tiles.forEach((leaf, i) => {
      const row = Math.floor((i * rows) / n);
      const [from, to] = [Math.ceil((row * n) / rows), Math.ceil(((row + 1) * n) / rows)];
      leaf.x0 = x0 + ((x1 - x0) * (i - from)) / (to - from);
      leaf.x1 = x0 + ((x1 - x0) * (i - from + 1)) / (to - from);
      leaf.y0 = y0 + ((y1 - y0) * from) / n;
      leaf.y1 = y0 + ((y1 - y0) * to) / n;
    });
  };
  const placed = treemap<Datum>()
    .tile(tile)
    .size([width, height])
    .round(true)
    .paddingInner((node) =>
      node.data.kind === "firm"
        ? 1
        : node.data.kind === "quarter" && grouping === "area"
          ? 10
          : gap,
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
  return {
    ring: outline(
      placed.flatMap((node) =>
        node.data.kind === "firm" && node.data.firm.top ? [box(node)] : [],
      ),
      gap / 2,
      RING / 2,
    ),
    areas: placed.flatMap((node): AreaBox[] => {
      if (node.data.kind !== "area") return [];
      const { firms: n, names } = quarter.areas[node.data.area];
      const { label, short } = AREAS[node.data.area];
      const room = node.x1 - node.x0 - 2 * AREA_PAD;
      // The fullest header the box is wide enough for.
      const [title, counts] = [
        [
          label,
          `${plural(n, "firm")}, ${plural(names, "name")}, ${formatShare(names, quarter.names)}`,
        ],
        [short, `${plural(n, "firm")}, ${plural(names, "name")}`],
        [short, plural(n, "firm")],
        [short, ""],
      ].find(([a = "", b = ""]) => textWidth(`${a} ${b}`) * 1.1 <= room) ?? [short, ""];
      return [{ ...box(node), area: node.data.area, label: title ?? short, counts: counts ?? "" }];
    }),
    firms: placed.flatMap((node): FirmBox[] =>
      node.data.kind !== "firm"
        ? []
        : [
            {
              ...box(node),
              firm: node.data.firm,
              strip: labels.get(node.data.firm.id)?.strip ?? false,
              label: labels.get(node.data.firm.id)?.label ?? "",
              note: labels.get(node.data.firm.id)?.note ?? [],
              tiles: (node.children ?? []).flatMap((leaf): TileBox[] =>
                leaf.data.kind === "tile"
                  ? [{ ...box(leaf), tile: leaf.data.tile, firm: leaf.data.firm }]
                  : [],
              ),
            },
          ],
    ),
  };
}
