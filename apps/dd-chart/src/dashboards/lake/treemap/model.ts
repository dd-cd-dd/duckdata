import type { HierarchyNode, HierarchyRectangularNode } from "d3-hierarchy";
import { formatBytes, formatCompact } from "../format";
import type { LakeNode, SchemaNode, TableNode } from "../hierarchy";

/** The measures a tile's area can stand for, in the order the radios offer them. */
export const METRIC_ORDER = ["bytes", "rows", "columns", "cells"] as const;
export type Metric = (typeof METRIC_ORDER)[number];

/** A tile's size under every metric, summed over its tables. */
export type Size = Readonly<Record<Metric, number>>;

export interface TableTile {
  readonly kind: "table";
  /** The table's node id: raw.bls.qcew.qtrly_singlefile */
  readonly id: string;
  readonly name: string;
  readonly node: TableNode;
  readonly size: Size;
}
/** A schema whose children are all tables: a dataset like raw.bls.qcew. */
export interface SchemaTile {
  readonly kind: "schema";
  /** The deepest node's id, so a merged raw.ffiec + hmda is raw.ffiec.hmda. */
  readonly id: string;
  /** The schema's last part, or several parts joined where single-child levels were merged. */
  readonly name: string;
  readonly node: SchemaNode;
  readonly size: Size;
  readonly children: readonly TableTile[];
}
/** A level above datasets (the lake, a layer, a source); "" is the lake itself. */
export interface GroupTile {
  readonly kind: "group";
  readonly id: string;
  readonly name: string;
  readonly node: SchemaNode;
  readonly size: Size;
  readonly children: readonly Tile[];
}
export type Tile = TableTile | SchemaTile | GroupTile;

/** What the tooltip describes: a laid-out node, and whether the keyboard reached it. */
export interface Pointed {
  readonly node: HierarchyRectangularNode<Tile>;
  readonly keyboard: boolean;
}

/** A summed node's value: d3 types it optional, but every node here is summed. */
export const valueOf = (n: HierarchyNode<Tile>): number => n.value ?? 0;

export interface MetricSpec {
  readonly key: Metric;
  /** The radio's label. */
  readonly label: string;
  /** The tooltip fact this metric plots, set in bold there. */
  readonly fact: "On disk" | "Rows" | "Columns" | "Rows × columns";
  /** What a table's area is, for the deck: "its parquet bytes on disk". */
  readonly area: string;
  /** The caption's one sentence about the metric. */
  readonly caption: string;
  /** A bare value: "14.0 GB", "276M", "2.01K". */
  readonly format: (v: number) => string;
  /** A value as a phrase: "14.0 GB", "276M rows", "1.06K columns". */
  readonly phrase: (v: number) => string;
}

export const METRICS: Readonly<Record<Metric, MetricSpec>> = {
  bytes: {
    key: "bytes",
    label: "Bytes",
    fact: "On disk",
    area: "parquet bytes on disk",
    caption: "Bytes are compressed parquet on disk.",
    format: formatBytes,
    phrase: formatBytes,
  },
  rows: {
    key: "rows",
    label: "Rows",
    fact: "Rows",
    area: "row count",
    caption: "Rows include rows stored inline in the catalog.",
    format: formatCompact,
    phrase: (v) => `${formatCompact(v)} ${v === 1 ? "row" : "rows"}`,
  },
  columns: {
    key: "columns",
    label: "Columns",
    fact: "Columns",
    area: "column count",
    caption:
      "Columns are top-level, so a struct counts once and every table gets area however small its data.",
    format: formatCompact,
    phrase: (v) => `${formatCompact(v)} ${v === 1 ? "column" : "columns"}`,
  },
  cells: {
    key: "cells",
    label: "Rows × columns",
    fact: "Rows × columns",
    area: "rows × columns",
    caption: "Rows × columns is the number of values stored, before compression.",
    format: formatCompact,
    phrase: (v) => `${formatCompact(v)} values`,
  },
};

const ZERO: Size = { bytes: 0, rows: 0, columns: 0, cells: 0 };

/**
 * The lake's node tree as tiles: lake -> layer -> source -> dataset -> table, sized by the catalog's
 * bytes, rows and top-level columns. A level above datasets with a single child is merged into it
 * (raw.ffiec + hmda -> "ffiec.hmda", id raw.ffiec.hmda), so every click on the map changes what is
 * shown.
 */
export function buildTree(node: LakeNode): Tile {
  if (node.level === "table") {
    const { bytes, rows, columns } = node.totals;
    return {
      kind: "table",
      id: node.id,
      name: node.name,
      node,
      size: { bytes, rows, columns, cells: rows * columns },
    };
  }
  const children = node.children.map(buildTree);
  const size = children.reduce<Size>(
    (a, { size: b }) => ({
      bytes: a.bytes + b.bytes,
      rows: a.rows + b.rows,
      columns: a.columns + b.columns,
      cells: a.cells + b.cells,
    }),
    ZERO,
  );
  const tables = children.filter((c) => c.kind === "table");
  if (node.level !== "lake" && tables.length === children.length)
    return { kind: "schema", id: node.id, name: node.name, node, size, children: tables };
  const [only] = children;
  if (node.level !== "lake" && only !== undefined && children.length === 1 && only.kind !== "table")
    return { ...only, name: `${node.name}.${only.name}` };
  return { kind: "group", id: node.id, name: node.name, node, size, children };
}

/** The label a view goes by in shares and headings: "the lake" or its dotted id. */
export function viewLabel(view: HierarchyNode<Tile>): string {
  return view.data.id === "" ? "the lake" : view.data.id;
}

/** The child of `view` that a click on `node` opens or selects, or undefined outside the view or at it. */
export function clickTarget<N extends HierarchyNode<Tile>>(node: N, view: Tile): N | undefined {
  return node.ancestors().find((a) => a.parent?.data === view);
}
