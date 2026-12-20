import { formatBytes, formatCompact, formatCount, plural } from "./format";
import type { LakeNode } from "./hierarchy";

/** One labelled fact of a tooltip, table or bar: "On disk" · "12.4 GB". */
export interface Fact {
  readonly label: string;
  readonly value: string;
}

/** What a node holds, in the fixed order: Tables (schema nodes only), On disk, Rows, Columns, Files. */
export function nodeFacts(node: LakeNode): Fact[] {
  const t = node.totals;
  return [
    ...(node.level === "table" ? [] : [{ label: "Tables", value: formatCount(t.tables) }]),
    { label: "On disk", value: t.files === 0 ? "inline in the catalog" : formatBytes(t.bytes) },
    { label: "Rows", value: formatCount(t.rows) },
    { label: "Columns", value: formatCount(t.columns) },
    { label: "Files", value: formatCount(t.files) },
  ];
}

/** The focus bar's compact facts: "dataset · 7 tables · 508M rows · 15.8 GB". */
export function nodeLine(node: LakeNode): string {
  const t = node.totals;
  return [
    node.level,
    node.level === "table" ? plural(t.columns, "column") : plural(t.tables, "table"),
    `${formatCompact(t.rows)} ${t.rows === 1 ? "row" : "rows"}`,
    t.files === 0 ? "inline in the catalog" : formatBytes(t.bytes),
  ].join(" · ");
}

/** The `classes` prop of every LayerChart Tooltip.Root in the lake dashboard. */
export const TIP = { container: "on-white bg-surface! text-ink" } as const;

/** Table-view classes: hairline rows, numbers right-aligned in tabular figures, nothing wraps. */
export const TABLE = {
  table: "w-full border-collapse text-[13px]",
  head: "border-b border-axis",
  row: "border-b border-hairline",
  th: "px-2 py-1.5 text-left font-medium whitespace-nowrap",
  thNum: "px-2 py-1.5 text-right font-medium whitespace-nowrap",
  td: "px-2 py-1.5 whitespace-nowrap",
  num: "px-2 py-1.5 text-right tabular-nums whitespace-nowrap",
} as const;

/** Section copy classes, in the order a section shows them (spec S6). */
export const COPY = {
  takeaway: "text-sm",
  caption: "text-sm text-secondary",
  note: "text-xs text-secondary",
  failed: "on-white rounded px-2 py-1 text-sm text-red-700",
} as const;

/** The one line a chart shows when its focus is a table with no parquet files. */
export const inlineNote = (id: string): string =>
  `${id} is stored inline in the catalog: it has no parquet files.`;
