import type { DataFile } from "../catalog";
import {
  formatBytes,
  formatBytesShort,
  formatCompactShort,
  formatCount,
  formatRatio,
  formatRatioShort,
  plural,
} from "../format";
import { kindLine, resolve, within, type Lake, type LakeNode, type SchemaNode } from "../hierarchy";
import { nodeFacts, type Fact } from "../ui";

export type Variable = "bytes" | "rows";
export type Position = "actual" | "relative";
/** What a row is, outermost first: a level's place here is one less than its id's segments. */
export const LEVELS = ["layer", "source", "dataset", "table"] as const;
export type Level = (typeof LEVELS)[number];

/** Rows with fewer files than this draw their dots only: a density of four points is noise. */
export const MIN_VIOLIN = 5;
/** Past this many table rows, each dataset's tables under MIN_VIOLIN files fold into one row. */
const MAX_TABLE_ROWS = 24;
/** The kernel's bandwidth in decades: one for every row, so their shapes compare. */
const BANDWIDTH = 0.08;
/** Steps in a row's density grid. */
const STEPS = 200;
/** Below this share of its row's peak the outline breaks, so a gap between clusters reads as one. */
const FLOOR = 0.01;
/** A run of the outline that never reaches this share reads as a dash, so only its dots are drawn. */
const RUN_MIN = 0.1;

export interface Placed {
  readonly file: DataFile;
  /** Where it is plotted: its value, or in relative mode that over its row's median. */
  readonly x: number;
  /** Vertical offset in [-1, 1] of half the band. */
  readonly dy: number;
  /** The row's density at this file, 0..1 of its peak (0 in a dot-only row): how crowded it is. */
  readonly local: number;
}

export interface Row {
  /** The node's id, or for a dataset's small tables folded together that id then ".~small". */
  readonly key: string;
  /** The node a click focuses: the row's own, or a folded row's dataset. */
  readonly node: LakeNode;
  /** The label: `dim` is the scope-relative prefix, `strong` the row's own name. */
  readonly dim: string;
  /** `dim` for narrow pages: its first and last segments ("data…qcew."), so layers stay apart. */
  readonly short: string;
  readonly strong: string;
  readonly title: string;
  readonly sub: string;
  readonly comment: string;
  /** What a click does. */
  readonly hint: string;
  readonly facts: readonly Fact[];
  /** The table view's cells, the same labels in every row. */
  readonly cells: readonly Fact[];
  readonly placed: readonly Placed[];
  /** Plotted values, and the outline as runs of [x, density 0..1]; undefined for a dot-only row. */
  readonly violin:
    | {
        readonly p10: number;
        readonly median: number;
        readonly p90: number;
        readonly runs: readonly (readonly (readonly [number, number])[])[];
      }
    | undefined;
}

export interface View {
  readonly rows: readonly Row[];
  readonly relative: boolean;
  readonly domain: readonly [number, number];
  /** The reference line: the target file size or the row median; none for rows per file. */
  readonly rule: { readonly x: number; readonly label: string } | undefined;
  readonly axisLabel: string;
  readonly formatTick: (v: number) => string;
}

/** A deterministic pseudo-random number in [-1, 1] per file id, so dots hold still across renders. */
const jitter = (id: number) => ((Math.imul(id + 1, 0x9e3779b1) >>> 0) / 2 ** 32) * 2 - 1;

/**
 * Groups the scope's files into rows and lays out each row's violin: a Gaussian kernel density of
 * log10(x), scaled to its own peak (so a 7-file row is as tall as a 1,336-file one), with each
 * file's dot jittered within the outline.
 */
export function buildView(
  lake: Lake,
  files: readonly DataFile[],
  {
    variable,
    level,
    position,
    scope,
  }: { variable: Variable; level: Level; position: Position; scope: SchemaNode },
): View {
  const relative = position === "relative";
  const valueOf = (file: DataFile) => file[variable];
  const format = (v: number) =>
    variable === "bytes" ? formatBytes(v) : formatCount(Math.round(v));

  // Table rows fold their small tables only when listing every table would be a wall of rows. A
  // dataset's single small table keeps its name, and the scoped dataset never folds, so a click on
  // a folded row always lists its tables.
  const tables = lake.tables.filter((t) => level === "table" && within(t.id, scope.id));
  const small = tables.filter(
    (t) => tables.length > MAX_TABLE_ROWS && t.totals.files < MIN_VIOLIN && t.parent !== scope,
  );
  const folds = new Set(
    small.filter((t) => small.some((o) => o !== t && o.parent === t.parent)).map((t) => t.id),
  );
  const groups = new Map<string, DataFile[]>();
  for (const file of files.filter(({ table }) => within(table, scope.id))) {
    const key = folds.has(file.table)
      ? `${file.schema}.~small`
      : file.table.split(".", LEVELS.indexOf(level) + 1).join(".");
    const group = groups.get(key);
    if (group === undefined) groups.set(key, [file]);
    else group.push(file);
  }

  const rows = [...groups].map(([key, unsorted]): Row => {
    const node = resolve(lake, key);
    const folded = node.id !== key;
    const own = unsorted.toSorted((a, b) => valueOf(a) - valueOf(b));
    const quantile = (p: number) => {
      const h = (own.length - 1) * p;
      const [a = 0, b = a] = own.slice(Math.floor(h), Math.floor(h) + 2).map(valueOf);
      return a + (b - a) * (h % 1);
    };
    const [p10, median, p90] = [quantile(0.1), quantile(0.5), quantile(0.9)];
    const unit = relative ? median : 1;

    // The density is cut at the smallest and largest file, so the outline never claims a file that
    // isn't there, but is at least 0.06 decades wide, so identical files still draw a sliver.
    const drawn = !folded && own.length >= MIN_VIOLIN;
    const logs = own.map((file) => Math.log10(valueOf(file) / unit));
    const [first = 0, last = first] = [logs[0], logs.at(-1)];
    const lo = Math.min(first, (first + last) / 2 - 0.03);
    const step = (Math.max(last, (first + last) / 2 + 0.03) - lo) / STEPS;
    const heights = Array.from({ length: drawn ? STEPS + 1 : 0 }, (_, i) =>
      logs.reduce((sum, l) => sum + Math.exp(-0.5 * ((lo + i * step - l) / BANDWIDTH) ** 2), 0),
    );
    const peak = Math.max(...heights);
    const runs: [number, number][][] = [[]];
    heights.forEach((height, i) => {
      if (height >= FLOOR * peak) runs.at(-1)?.push([10 ** (lo + i * step), height / peak]);
      else runs.push([]);
    });

    const count = new Set(own.map((file) => file.table)).size;
    const path = node.path.slice(scope.path.length);
    // "Other" than the dataset's tables with rows of their own, listed just above this one.
    const [prefix, separator, strong] = folded
      ? [path, ": ", plural(count, count < node.totals.tables ? "other table" : "table")]
      : [path.slice(0, -1), ".", node.name];
    const dim = prefix.length === 0 ? "" : `${prefix.join(".")}${separator}`;
    const held: Fact[] = [
      { label: "Tables", value: formatCount(count) },
      { label: "On disk", value: formatBytes(own.reduce((sum, file) => sum + file.bytes, 0)) },
      { label: "Files", value: formatCount(own.length) },
    ];
    // A folded row pools unrelated tables: its percentiles describe no one table.
    const middle = { label: "Median", value: folded ? "—" : format(median) };
    const spread = { label: "p90 ÷ p10", value: drawn ? formatRatio(p90 / p10) : "—" };
    return {
      key,
      node,
      dim,
      short: prefix.length > 2 ? `${prefix[0] ?? ""}…${prefix.at(-1) ?? ""}${separator}` : dim,
      strong,
      title: folded ? `${node.id}: ${strong}` : key,
      sub: folded
        ? `${formatCount(count)} tables with fewer than ${String(MIN_VIOLIN)} files each, in ${node.id}`
        : kindLine(node),
      comment: folded ? "" : node.comment.headline,
      hint: folded
        ? "Click to list these tables"
        : node.level === "table"
          ? "Click to select this table"
          : `Click to open ${key}`,
      facts: folded ? held : [...nodeFacts(node), middle, spread],
      cells: [
        ...held,
        { label: "Min", value: format(quantile(0)) },
        { label: "p10", value: folded ? "—" : format(p10) },
        middle,
        { label: "p90", value: folded ? "—" : format(p90) },
        { label: "Max", value: format(quantile(1)) },
        spread,
      ],
      // A dot spreads as far as the outline is thick at its value, but at least 0.45 of the band,
      // and never near the centre line: every dot stands clear of the p10–p90 bar.
      placed: own.map((file, i) => {
        const local = (heights[Math.round(((logs[i] ?? 0) - lo) / step)] ?? 0) / peak;
        const j = jitter(file.id);
        const reach = Math.max(0.9 * local, 0.45) - 0.3;
        const dy = drawn ? Math.sign(j) * (0.3 + Math.abs(j) * reach) : j * 0.35;
        return { file, x: valueOf(file) / unit, local, dy };
      }),
      violin: drawn
        ? {
            p10: p10 / unit,
            median: median / unit,
            p90: p90 / unit,
            runs: runs.filter((run) => run.some(([, d]) => d >= RUN_MIN)),
          }
        : undefined,
    };
  });
  rows.sort((a, b) => (a.key < b.key ? -1 : 1));

  const target = lake.targetFileSize;
  const rule = relative
    ? { x: 1, label: "row median" }
    : variable === "bytes"
      ? { x: target, label: `default target ${formatBytesShort(target)}` }
      : undefined;
  // Actual values share one domain over the whole lake, so a change of focus never moves the axis.
  const xs = relative ? rows.flatMap((row) => row.placed.map((p) => p.x)) : files.map(valueOf);
  return {
    rows,
    relative,
    domain: [Math.min(...xs) / 2, Math.max(...xs, rule?.x ?? 0) * 2],
    rule,
    axisLabel: `${variable === "bytes" ? "File size" : "Rows per file"}${relative ? " ÷ row median" : ""} (log scale)`,
    formatTick: relative
      ? formatRatioShort
      : variable === "bytes"
        ? formatBytesShort
        : formatCompactShort,
  };
}
