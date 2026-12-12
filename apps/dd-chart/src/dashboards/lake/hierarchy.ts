import { NO_COMMENT, type Catalog, type CatalogTable, type Comment } from "./catalog";
import { paints, type Paint } from "./palette";

/** The lake's levels, outermost first: duckdata.<layer>.<source>.<dataset>.<table>. */
export type Level = "lake" | "layer" | "source" | "dataset" | "table";

interface Totals {
  readonly tables: number;
  /** Top-level columns, summed over the tables */
  readonly columns: number;
  readonly rows: number;
  /** Bytes of live parquet files */
  readonly bytes: number;
  /** Live parquet files */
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
  /** The table's catalog comment, or the schema's; NO_COMMENT when there is none */
  readonly comment: Comment;
  /** The node's colour: a table takes its dataset's */
  readonly paint: Paint;
}

export type SchemaNode = Base & { readonly level: Exclude<Level, "table"> };
/** A table always sits in a schema, so its parent is never undefined. */
export type TableNode = Base & {
  readonly level: "table";
  readonly table: CatalogTable;
  readonly parent: SchemaNode;
};
export type LakeNode = SchemaNode | TableNode;

export interface Lake {
  readonly root: SchemaNode;
  /** Every node by id, the root under "" */
  readonly byId: ReadonlyMap<string, LakeNode>;
  /** Every live table, in schema then name order */
  readonly tables: readonly TableNode[];
  /** Schema nodes holding at least one table directly, in id order */
  readonly datasets: readonly SchemaNode[];
  /** The source names (second segment), sorted */
  readonly sources: readonly string[];
  /** The paint of any schema path (a table takes its dataset's path) */
  readonly paint: (path: readonly string[]) => Paint;
  readonly targetFileSize: number;
  /** The latest snapshot's ISO time, or "" */
  readonly snapshot: string;
}

const ZERO: Totals = { tables: 0, columns: 0, rows: 0, bytes: 0, files: 0, commented: 0 };

/** The node tree of the lake, its totals and paints, built once from the catalog. */
export function buildLake(catalog: Catalog): Lake {
  // Every schema that holds a live table, directly or below, with its totals.
  const totals = new Map<string, Totals>([["", ZERO]]);
  for (const t of catalog.tables) {
    const segments = t.schema.split(".");
    for (let depth = 0; depth <= segments.length; depth++) {
      const id = segments.slice(0, depth).join(".");
      const sum = totals.get(id) ?? ZERO;
      totals.set(id, {
        tables: sum.tables + 1,
        columns: sum.columns + t.columns.length,
        rows: sum.rows + t.rows,
        bytes: sum.bytes + t.bytes,
        files: sum.files + t.files,
        commented: sum.commented + (t.headline === "" ? 0 : 1),
      });
    }
  }
  const schemaIds = [...totals.keys()].sort();
  const paint = paints(
    schemaIds.filter((id) => id.split(".").length >= 3).map((id) => id.split(".")),
  );
  const tablesIn = new Map<string, CatalogTable[]>();
  for (const t of catalog.tables.toSorted((a, b) => a.name.localeCompare(b.name)))
    tablesIn.set(t.schema, (tablesIn.get(t.schema) ?? []).concat(t));

  const byId = new Map<string, LakeNode>();
  const tables: TableNode[] = [];
  const datasets: SchemaNode[] = [];
  function schemaNode(id: string, parent: SchemaNode | undefined): SchemaNode {
    const path = id === "" ? [] : id.split(".");
    const children: LakeNode[] = [];
    const node: SchemaNode = {
      id,
      name: path.at(-1) ?? "lake",
      path,
      parent,
      children,
      totals: totals.get(id) ?? ZERO,
      comment: catalog.schemaNotes.get(id) ?? NO_COMMENT,
      paint: paint(path),
      level:
        path.length === 0
          ? "lake"
          : path.length === 1
            ? "layer"
            : path.length === 2
              ? "source"
              : "dataset",
    };
    byId.set(id, node);
    const depth = path.length + 1;
    for (const child of schemaIds)
      if (
        child !== "" &&
        child.split(".").length === depth &&
        (id === "" || child.startsWith(`${id}.`))
      )
        children.push(schemaNode(child, node));
    const own = tablesIn.get(id) ?? [];
    if (own.length > 0) datasets.push(node);
    for (const t of own) {
      const table: TableNode = {
        id: `${id}.${t.name}`,
        name: t.name,
        path: [...path, t.name],
        parent: node,
        children: [],
        totals: {
          tables: 1,
          columns: t.columns.length,
          rows: t.rows,
          bytes: t.bytes,
          files: t.files,
          commented: t.headline === "" ? 0 : 1,
        },
        comment:
          t.headline === "" && t.notes.length === 0
            ? NO_COMMENT
            : { headline: t.headline, notes: t.notes },
        paint: paint(path),
        level: "table",
        table: t,
      };
      byId.set(table.id, table);
      tables.push(table);
      children.push(table);
    }
    return node;
  }
  const root = schemaNode("", undefined);

  return {
    root,
    byId,
    tables,
    datasets: datasets.toSorted((a, b) => a.id.localeCompare(b.id)),
    sources: [...new Set(schemaIds.flatMap((id) => id.split(".").slice(1, 2)))].sort(),
    paint,
    targetFileSize: catalog.targetFileSize,
    snapshot: catalog.snapshot,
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

/** The schema a node is shown in: the node itself, or a table's dataset. */
export function scopeOf(node: LakeNode): SchemaNode {
  return node.level === "table" ? node.parent : node;
}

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
export function within(id: string, ancestor: string): boolean {
  return ancestor === "" || id === ancestor || id.startsWith(`${ancestor}.`);
}

/** `id` written relative to `ancestor`: raw.bls.qcew under raw is bls.qcew. */
export function relative(id: string, ancestor: string): string {
  return ancestor === "" || !id.startsWith(`${ancestor}.`) ? id : id.slice(ancestor.length + 1);
}

/** What a node is, in words: "the whole lake", "layer", "source in raw", "table in raw.bls.qcew". */
export function kindLine(node: LakeNode): string {
  if (node.level === "lake") return "the whole lake";
  if (node.level === "layer") return "layer";
  const parent = node.parent?.id ?? "";
  return `${node.level} in ${parent === "" ? "the lake" : parent}`;
}
