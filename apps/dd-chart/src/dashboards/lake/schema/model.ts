import { hierarchy, partition, type HierarchyRectangularNode } from "d3-hierarchy";
import { TEXT } from "../../../font";
import type { ColumnInfo } from "../catalog";
import { formatBytes, formatPercent, formatShare } from "../format";
import { above, type Lake, type LakeNode, type TableNode } from "../hierarchy";
import { textWidth } from "../text";
import { nodeLine } from "../ui";

// The icicle over the shared lake tree: d3's partition gives every node its breadth (its columns),
// `layout` turns breadth and depth into bands for the current focus.

export type Node = HierarchyRectangularNode<LakeNode>;

/** What a band, a listing row or a rail entry is about. */
export type Target =
  | { readonly kind: "node"; readonly key: string; readonly node: Node }
  | {
      readonly kind: "column";
      readonly key: string;
      /** The table's icicle node */
      readonly node: Node;
      readonly table: TableNode;
      readonly column: ColumnInfo;
    };

export interface Band {
  readonly target: Target;
  /** Logical rectangle in chart pixels; may lie off the chart while zoomed */
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
  /** Depth of the band (a column's is its table's depth + 1): the keyboard moves along a lane */
  readonly lane: number;
  /** The node whose band this one belongs to: a column's is its table */
  readonly parent: Node | null;
  /** Whether any of the band is on the chart */
  readonly visible: boolean;
  readonly isFocus: boolean;
  /** A dataset stretched across the chart at a shallow focus, carrying a summary of its tables */
  readonly summary: boolean;
}

/** The icicle's root: the shared tree, breadth by columns, children by name. */
export const buildIcicle = (lake: Lake): Node =>
  partition<LakeNode>()(
    hierarchy<LakeNode>(lake.root, (n) => n.children)
      .sum((n) => (n.level === "table" ? n.columns.length : 0))
      .sort((a, b) => a.data.name.localeCompare(b.data.name)),
  );

export const nodeTarget = (node: Node): Target => ({ kind: "node", key: node.data.id, node });

/**
 * Smallest band, in pixels and counting its 1 px gap, that carries a table or column label: the
 * label's 13 px line, so a 640 px chart names every column of a table of up to 49.
 */
export const LABEL_MIN = 13;

/** A schema that holds tables and nothing else: a dataset such as data.bls.qcew. */
const isDataset = (n: Node): boolean => n.children?.every((c) => c.data.level === "table") ?? false;

/**
 * Whether the focus is too shallow for its tables to be read: when fewer than half of them would
 * get a band tall enough for a label, datasets take the width and tables shrink to a strip.
 */
export function isCompact(focus: Node, height: number): boolean {
  const tables = focus.leaves();
  const labelled = tables.filter(
    (t) => ((t.x1 - t.x0) / (focus.x1 - focus.x0)) * height >= LABEL_MIN,
  );
  return !isDataset(focus) && labelled.length * 2 < tables.length;
}

/**
 * The chart's last lane, in chart order: the columns of an open table, the datasets at a shallow
 * (compact) focus, otherwise every table under the focus.
 */
export function lastLane(focus: Node, compact: boolean): Target[] {
  const table = focus.data;
  if (table.level === "table")
    return table.columns.map((column) => ({
      kind: "column",
      key: `${table.id}#${String(column.id)}`,
      node: focus,
      table,
      column,
    }));
  return (compact ? focus.descendants().filter(isDataset) : focus.leaves()).map(nodeTarget);
}

/** A table's schema path below the focus, with a trailing dot: "bls.qcew." at the `data` focus. */
export const relativePath = (table: LakeNode, focus: LakeNode): string =>
  table.path
    .slice(focus.path.length, -1)
    .map((s) => `${s}.`)
    .join("");

/**
 * Every schema and table band (always, so a zoom can animate each from where it was), plus the
 * focused table's column bands. Breadth comes from the partition; position across from depth:
 * the focus takes a fixed band on the left, ancestors slide off it, descendants fill lanes to the
 * right, and a table always runs to the right edge.
 */
export function layout(
  root: Node,
  focus: Node,
  width: number,
  height: number,
  compact: boolean,
): Band[] {
  const narrow = width < 640;
  const focusW = narrow ? 120 : 176;
  // At a compact focus tables keep a strip at the right edge, one stripe each, for hover and keys.
  const strip = narrow ? 40 : 56;
  // Lane widths by depth: the lake, layers, sources, datasets.
  const lanes = narrow ? [0, 48, 70, 72] : [0, 72, 72, 96];
  // The lake itself has no band, so its layers start at the left edge.
  const left = focus.depth === 0 ? 0 : focusW;
  const scale = height / (focus.x1 - focus.x0);

  const bands = root.descendants().map((n): Band => {
    const y = (n.x0 - focus.x0) * scale;
    const h = (n.x1 - n.x0) * scale;
    const under = n.depth > focus.depth;
    const isTable = n.data.level === "table";
    const summary = compact && under && isDataset(n);
    const x = !under
      ? left - focusW * (focus.depth - n.depth + 1)
      : compact && isTable
        ? width - strip
        : lanes.slice(focus.depth + 1, n.depth).reduce((sum, w) => sum + w, left);
    const w = !under
      ? focusW
      : isTable
        ? width - x
        : summary
          ? width - strip - x
          : (lanes[n.depth] ?? 0);
    return {
      target: nodeTarget(n),
      x,
      y,
      w,
      h,
      lane: n.depth,
      parent: n.parent,
      visible: x < width && x + w > 0 && y < height - 1e-6 && y + h > 1e-6,
      isFocus: n === focus,
      summary,
    };
  });
  if (focus.data.level !== "table") return bands;
  const h = height / focus.data.columns.length;
  const columns = lastLane(focus, compact).map((target, i): Band => ({
    target,
    x: focusW,
    y: i * h,
    w: width - focusW,
    h,
    lane: focus.depth + 1,
    parent: focus,
    visible: true,
    isFocus: false,
    summary: false,
  }));
  return [...bands, ...columns];
}

/** A label naming one of an open table's largest columns at the end of its storage line. */
export interface ColumnLabel {
  readonly key: string;
  readonly name: string;
  /** Top-left corner and width in chart pixels */
  readonly x: number;
  readonly y: number;
  readonly w: number;
}

/** The label's patch of colour around its text, both sides together */
const LABEL_PAD = 4;
const LABEL_H = 14;

/**
 * When an open table's column bands are too thin to name, the five largest columns by bytes are
 * named at the end of their storage lines (or just above the line's end when the line runs to the
 * edge). A label wider than its band, or overlapping one already placed, is skipped.
 */
export function columnLabels(bands: readonly Band[], width: number, height: number): ColumnLabel[] {
  const sized = bands
    .flatMap(({ target: t, ...band }) =>
      t.kind === "column" && band.h < LABEL_MIN && t.column.bytes > 0
        ? [{ ...band, key: t.key, name: t.column.name, bytes: t.column.bytes }]
        : [],
    )
    .sort((a, b) => b.bytes - a.bytes);
  const placed: ColumnLabel[] = [];
  for (const { key, name, bytes, ...band } of sized.slice(0, 5)) {
    const w = textWidth(name, 400, TEXT.markLabel) + LABEL_PAD;
    if (w > band.w - 8) continue;
    const end = band.x + (bytes / (sized[0]?.bytes ?? bytes)) * (band.w - 1);
    const line = band.y + band.h - 2;
    const outside = end + 4 + w <= width - 4;
    const x = outside ? end + 4 : Math.max(band.x + 4, end - w);
    const y = Math.min(
      Math.max(outside ? line + 1 - LABEL_H / 2 : line - LABEL_H, 0),
      height - LABEL_H,
    );
    const clash = placed.some(
      (p) => x < p.x + p.w + 4 && p.x < x + w + 4 && y < p.y + LABEL_H && p.y < y + LABEL_H,
    );
    if (!clash) placed.push({ key, name, x, y, w });
  }
  return placed;
}

/** The share of a column's values that are null, as shown: "not null", or "—" when not known. */
export const nullShare = (c: ColumnInfo): string =>
  !c.nullable ? "not null" : c.nulls < 0 ? "—" : formatPercent(c.nulls);

/** A column's size and its share of the table's columns: "12.4 GB · 31% of table". */
export const onDisk = (c: ColumnInfo, table: TableNode): string => {
  const total = table.columns.reduce((sum, { bytes }) => sum + bytes, 0);
  return `${formatBytes(c.bytes)} · ${formatShare(c.bytes, total)} of table`;
};

/** The hover title of a min or max: the whole value, or what its mark stands for. */
export const statTitle = (stat: string): string =>
  stat === "—"
    ? "Not in the catalog"
    : stat === "''"
      ? "The empty string ''"
      : stat.startsWith("≈ ")
        ? `${stat.slice(2)} (cut short, not the exact value)`
        : stat;

/** What a click or Enter on a band does, to follow "Click to" or "Press to". */
export function action(target: Target, focus: Node, selectedKey: string | undefined): string {
  if (target.kind === "column") return target.key === selectedKey ? "deselect" : "select";
  const n = target.node.data;
  if (target.node === focus) return `go up to ${above(n).id || "the lake"}`;
  return n.level === "table" ? "see its columns" : `open ${n.id}`;
}

/** The accessible name of a band, before what activating it does. */
export const describe = (t: Target): string =>
  t.kind === "column"
    ? `${t.column.name}, ${t.column.type}, column ${String(t.column.ordinal)} of ${String(t.table.columns.length)}`
    : `${t.node.data.id}, ${nodeLine(t.node.data)}`;
