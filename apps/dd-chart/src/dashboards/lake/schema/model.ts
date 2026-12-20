import { hierarchy, partition, type HierarchyRectangularNode } from "d3-hierarchy";
import type { ColumnInfo, Stat } from "../catalog";
import { formatBytes, formatCount, formatPercent, plural } from "../format";
import { above, type Lake, type LakeNode, type Level, type TableNode } from "../hierarchy";
import { hoverFill } from "../palette";
import { storageKey, type ColumnStorage, type Load, type Storage } from "./load";

// The icicle over the shared lake tree: d3's partition gives every node its breadth (its columns),
// `layout` turns breadth and depth into bands for the current focus. Plain .ts, built once a lake.

export type Node = HierarchyRectangularNode<LakeNode>;

export interface Icicle {
  readonly root: Node;
  /** Every node by its shared id ("" is the lake) */
  readonly byId: ReadonlyMap<string, Node>;
}

/** What a band, a listing row or a rail entry is about. Column keys are `${table id}#${column id}`. */
export type Target =
  | { readonly kind: "node"; readonly key: string; readonly node: Node }
  | {
      readonly kind: "column";
      readonly key: string;
      /** The table's icicle node */
      readonly node: Node;
      readonly table: TableNode;
      readonly column: ColumnInfo;
      /** 0-based position among the table's columns */
      readonly index: number;
    };

export interface Band {
  readonly key: string;
  readonly target: Target;
  /** Logical rectangle in chart pixels; may lie off the chart while zoomed */
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
  /** Depth of the band (a column's is its table's depth + 1): the keyboard moves along a lane */
  readonly lane: number;
  readonly level: Level | "column";
  /** The node's colour, and that colour paler under the pointer */
  readonly fill: string;
  readonly hover: string;
  /** The raw layer's band, or a focus inside it: hatched */
  readonly hatched: boolean;
  /** Whether any of the band is on the chart */
  readonly visible: boolean;
  readonly isFocus: boolean;
  /** A dataset stretched across the chart at a shallow focus, carrying a summary of its tables */
  readonly summary: boolean;
}

export const columnKey = (table: LakeNode, columnId: number): string =>
  `${table.id}#${String(columnId)}`;

/** The id as written in copy: "lake" for the root. */
export const named = (node: LakeNode): string => (node.id === "" ? "lake" : node.id);

/** The icicle's hierarchy: the shared tree, breadth by columns, children by name. */
export function buildIcicle(lake: Lake): Icicle {
  const root = partition<LakeNode>().size([1, 1])(
    hierarchy<LakeNode>(lake.root, (n) => [...n.children])
      .sum((n) => (n.level === "table" ? n.table.columns.length : 0))
      .sort((a, b) => a.data.name.localeCompare(b.data.name)),
  );
  return { root, byId: new Map(root.descendants().map((n) => [n.data.id, n])) };
}

export const nodeTarget = (node: Node): Target => ({ kind: "node", key: node.data.id, node });

export function columnTarget(node: Node, index: number): Target | undefined {
  const table = node.data;
  if (table.level !== "table") return undefined;
  const column = table.table.columns[index];
  return column === undefined
    ? undefined
    : { kind: "column", key: columnKey(table, column.id), node, table, column, index };
}

/** The target a key names, if it names one. */
export function targetOf(icicle: Icicle, key: string): Target | undefined {
  const hash = key.lastIndexOf("#");
  const node = icicle.byId.get(hash < 0 ? key : key.slice(0, hash));
  if (node === undefined) return undefined;
  if (hash < 0) return nodeTarget(node);
  const table = node.data;
  if (table.level !== "table") return undefined;
  const id = Number(key.slice(hash + 1));
  return columnTarget(
    node,
    table.table.columns.findIndex((c) => c.id === id),
  );
}

/** Chart height for a chart `width` pixels wide. */
export const chartHeight = (width: number): number => (width >= 640 ? 640 : 480);

/**
 * Smallest band, in pixels and counting its 1 px gap, that carries a table or column label: the
 * label's 13 px line, so a 640 px chart names every column of a table of up to 49.
 */
export const LABEL_MIN = 13;

/** A schema that holds tables and nothing else: a dataset such as data.bls.qcew. */
export function isTerminal(n: Node): boolean {
  const children = n.children ?? [];
  return (
    n.data.level !== "table" &&
    children.length > 0 &&
    children.every((c) => c.data.level === "table")
  );
}

/** Whether `a` is `b` or one of its ancestors. */
export const covers = (a: Node, b: Node): boolean => b.ancestors().includes(a);

/**
 * Whether the focus is too shallow for its tables to be read: when fewer than half of them would
 * get a band tall enough for a label, datasets take the width and tables shrink to a strip.
 */
export function isCompact(focus: Node, height: number): boolean {
  if (focus.data.level === "table" || isTerminal(focus)) return false;
  const span = focus.x1 - focus.x0 || 1;
  const tables = focus.leaves().filter((l) => l.data.level === "table");
  const labelled = tables.filter((t) => ((t.x1 - t.x0) / span) * height >= LABEL_MIN);
  return labelled.length * 2 < tables.length;
}

/**
 * What the notes rail annotates: the chart's last lane. Columns of an open table; datasets at a
 * shallow (compact) focus; otherwise every table under the focus. All in chart order.
 */
export function railEntries(focus: Node, compact: boolean): Target[] {
  if (focus.data.level === "table") {
    return focus.data.table.columns.flatMap((_, i) => columnTarget(focus, i) ?? []);
  }
  return focus
    .descendants()
    .filter((n) => n !== focus && (compact ? isTerminal(n) : n.data.level === "table"))
    .map(nodeTarget);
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
  icicle: Icicle,
  focus: Node,
  width: number,
  height: number,
  compact: boolean,
): Band[] {
  const narrow = width < 640;
  const focusW = narrow ? 120 : 176;
  // At a compact focus tables keep a strip at the right edge, one stripe each, for hover and keys.
  const strip = narrow ? 40 : 56;
  const lane = (d: number) =>
    d === 1 ? (narrow ? 48 : 72) : d === 2 ? (narrow ? 56 : 72) : narrow ? 72 : 96;
  const fd = focus.depth;
  const span = focus.x1 - focus.x0 || 1;
  const start = (d: number) => {
    let x = fd === 0 ? 0 : focusW;
    for (let k = fd + 1; k < d; k++) x += lane(k);
    return x;
  };
  const onChart = (x: number, y: number, w: number, h: number) =>
    h > 0 && x < width && x + w > 0 && y < height - 1e-6 && y + h > 1e-6;

  const bands: Band[] = icicle.root.descendants().map((n): Band => {
    const d = n.depth;
    const y = ((n.x0 - focus.x0) / span) * height;
    const h = ((n.x1 - n.x0) / span) * height;
    const summary = compact && d > fd && isTerminal(n);
    const stripped = compact && d > fd && n.parent !== null && isTerminal(n.parent);
    const x =
      d < fd
        ? -focusW * (fd - d)
        : d === fd
          ? fd === 0
            ? -focusW
            : 0
          : stripped
            ? width - strip
            : start(d);
    const w =
      d <= fd
        ? focusW
        : n.data.level === "table"
          ? width - x
          : summary
            ? Math.max(width - strip - x, lane(d))
            : lane(d);
    const { fill } = n.data.paint;
    return {
      key: n.data.id,
      target: nodeTarget(n),
      x,
      y,
      w,
      h,
      lane: d,
      level: n.data.level,
      fill,
      hover: hoverFill(fill),
      // A focus below the layer has no layer band in view, so it carries the raw texture itself.
      hatched: n.data.paint.raw && (n.data.level === "layer" || n === focus),
      visible: onChart(x, y, w, h),
      isFocus: n === focus,
      summary,
    };
  });

  if (focus.data.level === "table") {
    const columns = focus.data.table.columns;
    const { fill } = focus.data.paint;
    columns.forEach((_, i) => {
      const target = columnTarget(focus, i);
      if (target === undefined) return;
      bands.push({
        key: target.key,
        target,
        x: focusW,
        y: (i * height) / columns.length,
        w: width - focusW,
        h: height / columns.length,
        lane: fd + 1,
        level: "column",
        fill,
        hover: hoverFill(fill),
        hatched: false,
        visible: true,
        isFocus: false,
        summary: false,
      });
    });
  }
  return bands;
}

/** A label naming one of an open table's largest columns at the end of its storage line. */
export interface ColumnLabel {
  readonly key: string;
  readonly name: string;
  readonly bytes: string;
  /** Top-left corner and width in chart pixels */
  readonly x: number;
  readonly y: number;
  readonly w: number;
}

/** Advance of an 11 px monospace glyph: the labels are mono, so width is length times this. */
const MONO_ADVANCE = 11 * 0.61;
/** The label's patch of colour around its text, both sides together */
const LABEL_PAD = 4;
const LABEL_H = 14;

/**
 * When an open table's column bands are too thin to name, the five largest columns by bytes are
 * named at the end of their storage lines (or just above the line's end when the line runs to the
 * edge). A label that would overlap one already placed is skipped; none before storage loads.
 */
export function columnLabels(
  bands: readonly Band[],
  storage: Load<Storage>,
  width: number,
  height: number,
): ColumnLabel[] {
  if (storage.state !== "ready") return [];
  const sized = bands.flatMap((b) => {
    const t = b.target;
    if (t.kind !== "column" || b.h >= LABEL_MIN) return [];
    const bytes = storage.value.get(storageKey(t.table.table.id, t.column.id))?.bytes ?? 0;
    return bytes > 0 ? [{ band: b, name: t.column.name, bytes }] : [];
  });
  const max = Math.max(0, ...sized.map((s) => s.bytes));
  const placed: ColumnLabel[] = [];
  for (const { band, name, bytes } of sized.toSorted((a, b) => b.bytes - a.bytes).slice(0, 5)) {
    const text = formatBytes(bytes);
    const w = (name.length + 1 + text.length) * MONO_ADVANCE + LABEL_PAD;
    const end = band.x + (bytes / max) * Math.max(band.w - 1, 0);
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
    if (!clash) placed.push({ key: band.key, name, bytes: text, x, y, w });
  }
  return placed;
}

/**
 * The share of a column's values that are null, or a sort sentinel when there is none to show:
 * -1 for a NOT NULL column, -2 when unknown (nested, not loaded, failed). A table inlined in the
 * catalog has no per-file counts, only whether the column holds a null: "has nulls" sorts just
 * above 0%.
 */
export function nullFraction(
  c: ColumnInfo,
  s: ColumnStorage | undefined,
  inlined: boolean,
): number {
  if (!c.nullable) return -1;
  if (c.nested) return -2;
  if (inlined) return c.hasNulls === "no" ? 0 : c.hasNulls === "yes" ? Number.MIN_VALUE : -2;
  if (s === undefined || s.values === 0) return -2;
  return s.nulls / s.values;
}

/** The share of a column's values that are null, as shown: "not null", "…" while loading, "—" unknown. */
export function nullShare(
  c: ColumnInfo,
  s: ColumnStorage | undefined,
  storage: Load<Storage>,
  inlined: boolean,
): string {
  if (!c.nullable) return "not null";
  if (c.nested) return "—";
  if (inlined) return c.hasNulls === "no" ? "0%" : c.hasNulls === "yes" ? "has nulls" : "—";
  if (storage.state === "loading") return "…";
  const p = nullFraction(c, s, inlined);
  return p < 0 ? "—" : formatPercent(p);
}

/** A min or max as shown: "—" when the catalog has none, '' for an empty string, ≈ when truncated. */
export const stat = (s: Stat): string =>
  s.kind === "none" ? "—" : `${s.exact ? "" : "≈ "}${s.text === "" ? "''" : s.text}`;

/** The hover title of a min or max: the full value, or what the mark stands for. */
export const statTitle = (s: Stat): string =>
  s.kind === "none"
    ? "No min/max stat in the catalog"
    : s.text === ""
      ? "The empty string ''"
      : s.exact
        ? s.text
        : `${s.text} (a truncated bound, not the exact value)`;

/**
 * "{k} of the tables carry a catalog comment", in words that hold for none, one, some and all;
 * `many` names the things ("the tables", "its columns"), `one` the only one ("the table").
 */
export function commentLine(k: number, n: number, many: string, one: string): string {
  if (n === 1) return `${one} ${k === 1 ? "carries a" : "carries no"} catalog comment`;
  if (k === 0) return `none of ${many} carries a catalog comment`;
  if (k === n) return `all ${formatCount(n)} of ${many} carry a catalog comment`;
  return `${formatCount(k)} of ${many} ${k === 1 ? "carries" : "carry"} a catalog comment`;
}

/** The accessible name of a band: what it is, its size, and what activating it does. */
export function describe(band: Band, selected: boolean): string {
  const t = band.target;
  if (t.kind === "column") {
    return `${t.column.name}, ${t.column.type}, column ${String(t.index + 1)} of ${String(t.table.table.columns.length)}. ${selected ? "Deselect" : "Select"}.`;
  }
  const n = t.node.data;
  const columns = plural(n.totals.columns, "column");
  const action = band.isFocus
    ? n.id === ""
      ? ""
      : ` Go up to ${named(above(n))}.`
    : n.level === "table"
      ? " Select."
      : " Open.";
  return n.level === "table"
    ? `${n.name}, table in ${n.parent.id}, ${columns}.${action}`
    : `${named(n)}, ${n.level}, ${plural(n.totals.tables, "table")}, ${columns}.${action}`;
}
