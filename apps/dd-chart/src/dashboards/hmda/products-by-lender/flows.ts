import { TEXT } from "../../../font";
import { LENDER_KIND_ORDER, type LenderKind } from "../data";
import { count, DIMS, type Cell, type Cut, type Dim } from "./model";

// The layout of the products chart: parallel sets. Three columns (lender type, then the cut's two
// dimensions) on one vertical scale, a node per value with loans, and between neighbouring columns
// a ribbon per source, target and lender type, so a type stays traceable to the last column.

export interface Node extends ReturnType<typeof count> {
  readonly key: string;
  readonly dim: Dim;
  readonly id: string;
  readonly label: string;
  readonly gloss: string;
  readonly x: number;
  readonly y: number;
  readonly h: number;
  /** The label, broken to fit its column (none where it cannot), and the middle of its lines. */
  readonly lines: readonly string[];
  readonly labelY: number;
}

export interface Link {
  readonly key: string;
  readonly kind: LenderKind;
  readonly source: Node;
  readonly target: Node;
  readonly loans: number;
  /** The loans from this source to this target across every lender type. */
  readonly path: number;
  readonly h: number;
  readonly d: string;
}

export const BAR = 10;
/** Between two nodes of a column. */
export const PAD = 8;
/** Between two lines of labels. */
export const LINE = 14;
const TOP = 30;
/** An upper estimate of the font's average advance. */
const GLYPH = TEXT.markLabel / 2;

/** `text` broken at spaces into lines of at most `max` characters, a longer word on its own. */
const wrap = (text: string, max: number): readonly string[] =>
  text.split(" ").reduce<readonly string[]>((lines, word) => {
    const longer = [...lines.slice(-1), word].join(" ");
    return longer.length <= max ? [...lines.slice(0, -1), longer] : [...lines, word];
  }, []);

export function layout(
  cells: readonly Cell[],
  { dims: [middle, last] }: Cut,
  { width, height, wide }: { width: number; height: number; wide: boolean },
) {
  // Margins for the widest labels of any cut, so the columns stay put between cuts. Narrow, the
  // middle column stands a little left, for its labels to fit before the last.
  const x0 = wide ? 142 : 64;
  const x2 = width - (wide ? 200 : 0.31 * width + 16);
  const x1 = x0 + (x2 - x0) * (wide ? 0.5 : 0.4);

  const most = Math.max(
    ...(["kind", middle, last] as const).map((dim) => new Set(cells.map((c) => c[dim])).size),
  );
  const scale = (height - TOP - 10 - PAD * (most - 1)) / count(cells).loans;

  /** The nodes of `dim` at `x`, their labels no wider than `room`. */
  const column = (dim: Dim, x: number, room: number): readonly Node[] => {
    let y = TOP;
    const nodes = Object.entries(DIMS[dim].values).flatMap(([id, { label, gloss }]) => {
      const tally = count(cells.filter((c) => c[dim] === id));
      if (tally.loans === 0) return [];
      const h = tally.loans * scale;
      const node = { ...tally, key: `${dim}:${id}`, dim, id, label, gloss, x, y, h };
      y += h + PAD;
      const lines = wrap(label, room / GLYPH);
      // Narrow, a middle label taller than its bar would run into its neighbours: a tap names it.
      const fits = wide || dim !== middle || lines.length * LINE <= h + PAD;
      return [{ ...node, lines: fits ? lines : [] }];
    });
    // Each label at its node's middle, pushed down clear of the one above, then up from the bottom.
    let edge = TOP;
    const down = nodes.map((n) => {
      const half = (n.lines.length * LINE) / 2;
      const labelY = Math.max(n.y + n.h / 2, edge + half);
      edge = labelY + half;
      return { ...n, labelY, half };
    });
    edge = height;
    return down
      .toReversed()
      .map(({ half, ...n }) => {
        const labelY = Math.min(n.labelY, edge - half);
        edge = labelY - half;
        return { ...n, labelY };
      })
      .toReversed();
  };

  /** The ribbons between two columns, stacked at either end by the node at the other, then lender type. */
  const ribbons = (left: readonly Node[], right: readonly Node[]): readonly Link[] => {
    const filled = new Map(right.map((n) => [n, n.y]));
    return left.flatMap((source) => {
      let sy = source.y;
      return right.flatMap((target) => {
        const path = count(
          cells.filter((c) => c[source.dim] === source.id && c[target.dim] === target.id),
        );
        return LENDER_KIND_ORDER.filter((kind) => path.byKind[kind] > 0).map((kind): Link => {
          const loans = path.byKind[kind];
          const h = loans * scale;
          const ty = filled.get(target) ?? target.y;
          const [from, to] = [source.x + BAR, target.x];
          const mid = (from + to) / 2;
          const top = ["M", from, sy, "C", mid, sy, mid, ty, to, ty];
          const bottom = ["L", to, ty + h, "C", mid, ty + h, mid, sy + h, from, sy + h, "Z"];
          sy += h;
          filled.set(target, ty + h);
          return {
            key: `${source.key}>${target.key}:${kind}`,
            kind,
            source,
            target,
            loans,
            path: path.loans,
            h,
            d: [...top, ...bottom].join(" "),
          };
        });
      });
    });
  };

  const kinds = column("kind", x0, x0 - PAD);
  const middles = column(middle, x1, x2 - x1 - BAR - 2 * PAD);
  const lasts = column(last, x2, width - x2 - BAR - PAD);
  return {
    nodes: [...kinds, ...middles, ...lasts],
    links: [...ribbons(kinds, middles), ...ribbons(middles, lasts)],
    heads: [
      { text: DIMS.kind.label, x: x0 + BAR },
      { text: DIMS[middle].label, x: x1 },
      { text: DIMS[last].label, x: x2 },
    ],
  };
}
