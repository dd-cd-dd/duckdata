import { TEXT } from "../../../font";
import { LENDER_KIND_ORDER, LENDER_KINDS, type LenderKind } from "../data";
import { formatCompact } from "../format";
import { DIMS, type Dim, type Preset, type Products, type Value } from "./model";

// The layout of the products chart, pure and drawn nowhere: parallel sets. Three columns (lender
// type, then the preset's two product dimensions), one vertical scale for all of them, a node per
// value with loans, and between neighbouring columns one ribbon per (source, target, lender type).
// In the second gap the lender type travels with the ribbon, so it stays traceable to the end.

export type Column = 0 | 1 | 2;

export interface Node {
  /** Stable across redraws of one preset, never across presets: the hover state holds it. */
  readonly key: string;
  readonly column: Column;
  /** The lender type for the first column, else a product dimension. */
  readonly dim: Dim | "kind";
  readonly id: string;
  readonly label: string;
  readonly gloss: string;
  readonly unknown: boolean;
  readonly loans: number;
  /** The node's loans by lender type. */
  readonly byKind: Readonly<Record<LenderKind, number>>;
  readonly x: number;
  readonly y: number;
  readonly h: number;
}

export interface Link {
  readonly key: string;
  readonly gap: 0 | 1;
  readonly kind: LenderKind;
  readonly source: Node;
  readonly target: Node;
  readonly loans: number;
  /** The loans from this source to this target across every lender type. */
  readonly path: number;
  readonly h: number;
  /** The filled outline of the ribbon. */
  readonly d: string;
}

export interface Label {
  readonly node: Node;
  readonly x: number;
  readonly y: number;
  readonly anchor: "start" | "end";
  /** The name, broken into lines where the column is narrow. */
  readonly lines: readonly string[];
  /** The loans, compact; empty where there is no room for them. */
  readonly count: string;
  /** The count follows the name on its last line; else it has a line of its own. */
  readonly inline: boolean;
  /** How many lines of text it takes. */
  readonly rows: number;
}

export interface Layout {
  readonly nodes: readonly Node[];
  readonly links: readonly Link[];
  readonly labels: readonly Label[];
  /** Each column's heading: the dimension's name and where it is set. */
  readonly heads: readonly {
    readonly text: string;
    readonly x: number;
    readonly anchor: "start" | "end";
  }[];
  /** The space between two nodes in a column. */
  readonly nodePad: number;
}

export const BAR = 10;
/** The least distance between two labels' baselines in a column. */
export const LINE = 14;
/** The text's average advance as a fraction of its size: a close upper estimate for the charts' font, to size margins from. */
const GLYPH = 0.5;
const COLUMNS = [0, 1, 2] as const;

const textWidth = (text: string, size: number): number => text.length * size * GLYPH;

/** `text` broken at spaces into lines no wider than `max` pixels at `size` (a longer word keeps its own). */
function wrap(text: string, size: number, max: number): readonly string[] {
  const lines: string[] = [];
  for (const word of text.split(" ")) {
    const last = lines.at(-1);
    if (last !== undefined && textWidth(`${last} ${word}`, size) <= max)
      lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return lines;
}

/** Centres `ys` (sorted, wanted) moved so labels `rows` lines tall keep clear of each other and inside `[lo, hi]`. */
function spread(ys: readonly number[], rows: readonly number[], lo: number, hi: number): number[] {
  const half = (i: number): number => ((rows[i] ?? 1) * LINE) / 2;
  const clear = (i: number): number => half(i) + half(i + 1);
  const out = [...ys];
  for (let i = 0; i < out.length; i++)
    out[i] = Math.max(out[i] ?? 0, i === 0 ? lo + half(0) : (out[i - 1] ?? 0) + clear(i - 1));
  for (let i = out.length - 1; i >= 0; i--)
    out[i] = Math.min(
      out[i] ?? 0,
      i === out.length - 1 ? hi - half(i) : (out[i + 1] ?? 0) - clear(i),
    );
  // Squeezed against the bottom, the first may now sit above `lo`: forward again from `lo`.
  for (let i = 0; i < out.length; i++)
    out[i] = Math.max(out[i] ?? 0, i === 0 ? lo + half(0) : (out[i - 1] ?? 0) + clear(i - 1));
  return out;
}

export function layout(
  products: Products,
  preset: Preset,
  box: { readonly width: number; readonly height: number; readonly wide: boolean },
): Layout {
  const { width, height, wide } = box;
  const dims: readonly ["kind" | Dim, Dim, Dim] = ["kind", preset.dims[0], preset.dims[1]];
  const font = TEXT.markLabel;
  const nodePad = wide ? 8 : 6;

  // Loans in every node (and by lender type) and in every ribbon, in one pass over the cells.
  const nodeTally = new Map<string, Record<LenderKind, number>>();
  const linkTally = new Map<
    string,
    { gap: 0 | 1; from: string; to: string; kind: LenderKind; loans: number }
  >();
  const pathTally = new Map<string, number>();
  for (const cell of products.cells) {
    const ids: readonly [string, string, string] = [
      cell.kind,
      cell[preset.dims[0]],
      cell[preset.dims[1]],
    ];
    for (const c of COLUMNS) {
      const key = `${String(c)}:${ids[c]}`;
      const tally = nodeTally.get(key) ?? { nonbank: 0, bank: 0, credit_union: 0 };
      tally[cell.kind] += cell.loans;
      nodeTally.set(key, tally);
    }
    for (const gap of [0, 1] as const) {
      const [from, to] = gap === 0 ? [ids[0], ids[1]] : [ids[1], ids[2]];
      const path = `${String(gap)}:${from}>${to}`;
      pathTally.set(path, (pathTally.get(path) ?? 0) + cell.loans);
      const key = `${path}:${cell.kind}`;
      const link = linkTally.get(key) ?? { gap, from, to, kind: cell.kind, loans: 0 };
      link.loans += cell.loans;
      linkTally.set(key, link);
    }
  }
  const loansOf = (c: Column, id: string): number => {
    const t = nodeTally.get(`${String(c)}:${id}`);
    return t === undefined ? 0 : t.nonbank + t.bank + t.credit_union;
  };

  // The nodes' values top to bottom, only those with loans.
  const kindValues: readonly Value[] = LENDER_KIND_ORDER.map((kind) => ({
    key: kind,
    label: LENDER_KINDS[kind].plural,
    gloss: LENDER_KINDS[kind].gloss,
    unknown: false,
  }));
  const present: readonly (readonly Value[])[] = COLUMNS.map((c) => {
    const d = dims[c];
    const all: readonly Value[] = d === "kind" ? kindValues : DIMS[d].values;
    return all.filter((v) => loansOf(c, v.key) > 0);
  });

  // Margins: the first column's labels sit on its left (name, then count on its own line), the
  // last column's on its right (the count after the name). Narrow, names wrap to a share of the width.
  const cap = [width * 0.17, Infinity, width * 0.31] as const;
  const names = (c: Column, max: number): readonly (readonly string[])[] =>
    (present[c] ?? []).map((v) => wrap(v.label, font, wide ? Infinity : Math.min(max, cap[c])));
  const widest = (c: Column): number =>
    Math.max(
      ...(present[c] ?? []).map((v, i) => {
        const text = (names(c, Infinity)[i] ?? [v.label]).reduce((a, b) =>
          a.length >= b.length ? a : b,
        );
        return textWidth(
          wide && c === 2 ? `${text}  ${formatCompact(loansOf(c, v.key))}` : text,
          font,
        );
      }),
    );
  const pad = {
    top: 30,
    bottom: 10,
    left: 8 + widest(0) + 8,
    right: BAR + 6 + widest(2) + 2,
  };
  const most = Math.max(...present.map((vs) => vs.length));
  const k = (height - pad.top - pad.bottom - nodePad * (most - 1)) / products.loans;
  // Narrow, the middle column stands a little left, for its labels to fit before the last.
  const [x0, x2] = [pad.left, width - pad.right];
  const xs = [x0, x0 + (x2 - x0) * (wide ? 0.5 : 0.4), x2] as const;

  const nodes: readonly Node[] = COLUMNS.flatMap((c) => {
    let y = pad.top;
    return (present[c] ?? []).map((v): Node => {
      const byKind = nodeTally.get(`${String(c)}:${v.key}`) ?? {
        nonbank: 0,
        bank: 0,
        credit_union: 0,
      };
      const loans = byKind.nonbank + byKind.bank + byKind.credit_union;
      const node: Node = {
        key: `${preset.key}:${String(c)}:${v.key}`,
        column: c,
        dim: dims[c],
        id: v.key,
        label: v.label,
        gloss: v.gloss,
        unknown: v.unknown,
        loans,
        byKind,
        x: xs[c],
        y,
        h: loans * k,
      };
      y += node.h + nodePad;
      return node;
    });
  });
  const nodeAt = (c: Column, id: string): Node | undefined =>
    nodes.find((n) => n.column === c && n.id === id);

  // The ribbons. Each takes a slice of both its nodes: stacked at the source by target then lender
  // type, at the target by source then lender type, which fans out where type-first tangles.
  const rows = [...linkTally.values()].flatMap((t) => {
    const [source, target] = [nodeAt(t.gap, t.from), nodeAt(t.gap === 0 ? 1 : 2, t.to)];
    return source === undefined || target === undefined
      ? []
      : [{ ...t, source, target, order: LENDER_KIND_ORDER.indexOf(t.kind) }];
  });
  const order = (n: Node): number => nodes.indexOf(n);
  const startAtSource = new Map<(typeof rows)[number], number>();
  const startAtTarget = new Map<(typeof rows)[number], number>();
  for (const n of nodes) {
    for (const [side, starts] of [
      ["source", startAtSource],
      ["target", startAtTarget],
    ] as const) {
      const other = side === "source" ? "target" : "source";
      let y = n.y;
      for (const r of rows
        .filter((r) => r[side] === n)
        .toSorted((a, b) => order(a[other]) - order(b[other]) || a.order - b.order)) {
        starts.set(r, y);
        y += r.loans * k;
      }
    }
  }
  const links: readonly Link[] = rows.map((r): Link => {
    const [sy, ty, h] = [startAtSource.get(r) ?? 0, startAtTarget.get(r) ?? 0, r.loans * k];
    const [x0, x1] = [r.source.x + BAR, r.target.x];
    const xm = (x0 + x1) / 2;
    return {
      key: `${preset.key}:${String(r.gap)}:${r.from}>${r.to}:${r.kind}`,
      gap: r.gap,
      kind: r.kind,
      source: r.source,
      target: r.target,
      loans: r.loans,
      path: pathTally.get(`${String(r.gap)}:${r.from}>${r.to}`) ?? r.loans,
      h,
      d: `M${String(x0)},${String(sy)}C${String(xm)},${String(sy)} ${String(xm)},${String(ty)} ${String(x1)},${String(ty)}L${String(x1)},${String(ty + h)}C${String(xm)},${String(ty + h)} ${String(xm)},${String(sy + h)} ${String(x0)},${String(sy + h)}Z`,
    };
  });

  // The labels: beside each node, pushed apart within a column and kept inside the drawing.
  const gapWidth = xs[2] - xs[1] - BAR;
  const labels: readonly Label[] = COLUMNS.flatMap((c) => {
    const here = nodes.filter((n) => n.column === c);
    const room = c === 1 ? gapWidth - 10 : Infinity;
    const broken = names(c, room);
    const all = here.map((node, i) => {
      const lines = broken[i] ?? [node.label];
      const count = formatCompact(node.loans);
      // The middle column's labels sit over the ribbons and must not reach the next bar.
      const inline =
        c !== 0 && lines.length === 1 && textWidth(`${node.label}  ${count}`, font) <= room;
      const shown = wide && (c === 0 || inline);
      return {
        node,
        lines,
        count: shown ? count : "",
        inline,
        rows: lines.length + (shown && !inline ? 1 : 0),
      };
    });
    // Narrow, a middle label taller than its bar would run into its neighbours: hovering names it.
    const made = wide || c !== 1 ? all : all.filter((m) => m.rows * LINE <= m.node.h + nodePad);
    const ys = spread(
      made.map((m) => m.node.y + m.node.h / 2),
      made.map((m) => m.rows),
      pad.top - 4,
      height - pad.bottom + 4,
    );
    return made.map((m, i): Label => ({
      ...m,
      x: c === 0 ? m.node.x - 8 : m.node.x + BAR + 6,
      y: ys[i] ?? m.node.y,
      anchor: c === 0 ? "end" : "start",
    }));
  });

  // Headings: the last kept inside the drawing, and any that would run into the next left out
  // (the labels name the column anyway).
  const [head1, head2] = [DIMS[preset.dims[0]].label, DIMS[preset.dims[1]].label];
  const headWidth = (text: string): number => textWidth(text, TEXT.axisTitle);
  const overflows = xs[2] + headWidth(head2) > width - 2;
  const last = overflows
    ? { text: head2, x: width - 2, anchor: "end" as const, left: width - 2 - headWidth(head2) }
    : { text: head2, x: xs[2], anchor: "start" as const, left: xs[2] };
  const right = Math.max(xs[0] + BAR, headWidth("Lender type"));
  const first = { text: "Lender type", x: right, anchor: "end" as const, right };
  const heads = [
    first,
    ...(xs[1] + headWidth(head1) + 8 <= last.left && xs[1] >= first.right + 8
      ? [{ text: head1, x: xs[1], anchor: "start" as const }]
      : []),
    last,
  ];

  return { nodes, links, labels, heads, nodePad };
}
