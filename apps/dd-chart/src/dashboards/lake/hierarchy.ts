import type { Catalog, CatalogTable, ColumnInfo, Comment } from "./catalog";
import { paintOf, type Paint } from "./palette";

/** The lake's levels, outermost first: duckdata.<layer>.<source>.<dataset>.<table>. */
export type Level = "lake" | "layer" | "source" | "dataset" | "table";

interface Totals {
  readonly tables: number;
  /** Top-level columns, summed over the tables */
  readonly columns: number;
  readonly rows: number;
  /** Bytes and number of live parquet files */
  readonly bytes: number;
  readonly files: number;
  /** Tables whose catalog comment has a headline */
  readonly commented: number;
}

interface Base {
  /** The dotted qualified name: "" (the lake), "raw", "raw.bls.qcew", "raw.bls.qcew.qtrly_singlefile" */
  readonly id: string;
  /** The last segment of the id; "lake" at the root */
  readonly name: string;
  /** The id's segments; [] at the root */
  readonly path: readonly string[];
  readonly parent: SchemaNode | undefined;
  /** Schema nodes, then tables, each sorted by name; [] for a table */
  readonly children: readonly LakeNode[];
  readonly totals: Totals;
  /** The table's catalog comment; empty for a schema, which DuckLake keeps none for */
  readonly comment: Comment;
  /** The node's colour: its source's, or neutral above the sources */
  readonly paint: Paint;
}

export type SchemaNode = Base & { readonly level: Exclude<Level, "table"> };
/** A table always sits in a schema, so its parent is never undefined. */
export type TableNode = Base & {
  readonly level: "table";
  readonly columns: readonly ColumnInfo[];
  readonly parent: SchemaNode;
};
export type LakeNode = SchemaNode | TableNode;

export interface Lake {
  readonly root: SchemaNode;
  /** Every node by id, the root under "" */
  readonly byId: ReadonlyMap<string, LakeNode>;
  /** Every live table, in schema then name order */
  readonly tables: readonly TableNode[];
  readonly targetFileSize: number;
}

/** The node tree of the lake, built once from the catalog. */
export function buildLake({ tables: all, targetFileSize }: Catalog): Lake {
  const byId = new Map<string, LakeNode>();
  const tables: TableNode[] = [];
  function schemaNode(path: readonly string[], parent: SchemaNode | undefined): SchemaNode {
    const id = path.join(".");
    const held = all.filter((t) => within(t.schema, id));
    const children: LakeNode[] = [];
    const node: SchemaNode = {
      id,
      name: path.at(-1) ?? "lake",
      path,
      parent,
      children,
      totals: totalsOf(held),
      comment: { headline: "", notes: [] },
      paint: paintOf(path),
      level: (["lake", "layer", "source"] as const)[path.length] ?? "dataset",
    };
    byId.set(id, node);
    for (const name of new Set(held.flatMap((t) => t.schema.split(".").at(path.length) ?? [])))
      children.push(schemaNode([...path, name], node));
    for (const t of held.filter(({ schema }) => schema === id)) {
      const table: TableNode = {
        id: `${id}.${t.name}`,
        name: t.name,
        path: [...path, t.name],
        parent: node,
        children: [],
        totals: totalsOf([t]),
        comment: t.comment,
        paint: node.paint,
        level: "table",
        columns: t.columns,
      };
      byId.set(table.id, table);
      tables.push(table);
      children.push(table);
    }
    return node;
  }
  return { root: schemaNode([], undefined), byId, tables, targetFileSize };
}

function totalsOf(tables: readonly CatalogTable[]): Totals {
  const sum = (of: (t: CatalogTable) => number) => tables.reduce((total, t) => total + of(t), 0);
  return {
    tables: tables.length,
    columns: sum((t) => t.columns.length),
    rows: sum((t) => t.rows),
    bytes: sum((t) => t.bytes),
    files: sum((t) => t.files),
    commented: sum((t) => (t.comment.headline === "" ? 0 : 1)),
  };
}

/** The node with this id, else the nearest dotted prefix that is a node, else the root. */
export function resolve(lake: Lake, id: string): LakeNode {
  for (let probe = id; probe !== ""; probe = probe.slice(0, Math.max(0, probe.lastIndexOf(".")))) {
    const node = lake.byId.get(probe);
    if (node !== undefined) return node;
  }
  return lake.root;
}

/** True for a dataset: a schema with nothing but tables in it. */
export const isDataset = ({ level, children }: LakeNode): boolean =>
  level !== "table" && children.every((c) => c.level === "table");

/** The schema a node is shown in: the node itself, or a table's dataset. */
export const scopeOf = (node: LakeNode): SchemaNode =>
  node.level === "table" ? node.parent : node;

/**
 * Where Up goes from a node: a table's dataset; otherwise the nearest ancestor with two or more
 * children (so raw.ffiec.hmda goes to raw), else the root. The root returns itself.
 */
export function above(node: LakeNode): LakeNode {
  if (node.level === "table") return node.parent;
  let up = node.parent;
  while (up?.parent !== undefined && up.children.length < 2) up = up.parent;
  return up ?? node;
}

/** True when `id` is `ancestor` or sits under it; "" is the lake and holds everything. */
export const within = (id: string, ancestor: string): boolean =>
  ancestor === "" || id === ancestor || id.startsWith(`${ancestor}.`);

/** `id` written relative to `ancestor`: raw.bls.qcew under raw is bls.qcew. */
export const relative = (id: string, ancestor: string): string =>
  ancestor !== "" && id.startsWith(`${ancestor}.`) ? id.slice(ancestor.length + 1) : id;

/** What a node is, in words: "the whole lake", "layer", "source in raw", "table in raw.bls.qcew". */
export function kindLine(node: LakeNode): string {
  if (node.level === "lake") return "the whole lake";
  return node.level === "layer" ? "layer" : `${node.level} in ${node.parent?.id ?? "the lake"}`;
}
