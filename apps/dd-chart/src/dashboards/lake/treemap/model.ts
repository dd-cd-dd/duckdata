import type { HierarchyNode } from "d3-hierarchy";
import { formatBytes, formatCompact } from "../format";
import type { LakeNode } from "../hierarchy";

export interface Metric {
  readonly value: string;
  /** The radio's label, and the tooltip fact set in bold. */
  readonly label: string;
  /** What a tile's area is, for the deck and the list: "row count". */
  readonly area: string;
  /** A node's size; a map node sums its tables'. */
  readonly of: (totals: LakeNode["totals"]) => number;
  readonly format: (v: number) => string;
}

/** The measures a tile's area can stand for, in the order the radios offer them. */
export const METRICS = [
  {
    value: "bytes",
    label: "On disk",
    area: "parquet bytes on disk",
    of: (t) => t.bytes,
    format: formatBytes,
  },
  {
    value: "rows",
    label: "Rows",
    area: "row count",
    of: (t) => t.rows,
    format: formatCompact,
  },
  {
    value: "columns",
    label: "Columns",
    area: "column count",
    of: (t) => t.columns,
    format: formatCompact,
  },
  {
    value: "cells",
    label: "Rows × columns",
    area: "rows × columns",
    of: (t) => t.rows * t.columns,
    format: formatCompact,
  },
] as const satisfies readonly Metric[];

/** The id pointed at ("" for none): by the mouse on the map, a list row, or a keyboard stop. */
export interface Pointer {
  readonly from: "map" | "list" | "keys";
  readonly id: string;
}

/** A summed node's value: d3 types it optional, but every node here is summed. */
export const valueOf = (n: HierarchyNode<LakeNode>): number => n.value ?? 0;

/** True for a dataset: a schema with nothing but tables in it. */
export const isDataset = ({ level, children }: LakeNode): boolean =>
  level !== "table" && children.every((c) => c.level === "table");

/** The label a view goes by in shares and headings: "the lake" or its dotted id. */
export const viewLabel = ({ data: { id } }: HierarchyNode<LakeNode>): string =>
  id === "" ? "the lake" : id;

/** The child of `view` that a click on `node` opens or selects; undefined at the view or outside it. */
export const clickTarget = <N extends HierarchyNode<LakeNode>>(
  node: N,
  view: LakeNode,
): N | undefined => node.ancestors().find((a) => a.parent?.data === view);

/** Arrow keys, Home and End move focus among the elements matching `stops`, wrapping at the ends. */
export function walk(e: KeyboardEvent, stops: string) {
  const all = [...document.querySelectorAll<HTMLElement | SVGElement>(stops)];
  const at = all.findIndex((el) => el === e.currentTarget);
  const moves: Readonly<Record<string, number>> = {
    ArrowRight: at + 1,
    ArrowDown: at + 1,
    ArrowLeft: at - 1,
    ArrowUp: at - 1,
    Home: 0,
    End: -1,
  };
  const to = moves[e.key];
  if (to === undefined) return;
  e.preventDefault();
  all.at(to % all.length)?.focus();
}
