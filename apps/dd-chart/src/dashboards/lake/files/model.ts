import type { DataFile } from "../catalog";
import {
  decades,
  formatBytes,
  formatBytesShort,
  formatCompactShort,
  formatCount,
  formatRatio,
  formatRatioShort,
} from "../format";
import { kindLine, within, type Lake, type SchemaNode } from "../hierarchy";
import type { Paint } from "../palette";
import { nodeFacts, type Fact } from "../ui";

export type Variable = "bytes" | "rows";
export type Level = "layer" | "source" | "dataset" | "table";
export type Position = "actual" | "relative";

export const VARIABLES: readonly { readonly value: Variable; readonly label: string }[] = [
  { value: "bytes", label: "File size" },
  { value: "rows", label: "Rows per file" },
];
export const LEVELS: readonly { readonly value: Level; readonly label: string }[] = [
  { value: "layer", label: "Layer" },
  { value: "source", label: "Source" },
  { value: "dataset", label: "Dataset" },
  { value: "table", label: "Table" },
];
export const POSITIONS: readonly { readonly value: Position; readonly label: string }[] = [
  { value: "actual", label: "Actual values" },
  { value: "relative", label: "Relative to median" },
];
export const LEVEL_HINTS: Readonly<Record<Level, string>> = {
  layer: "raw and data",
  source: "e.g. raw.bls",
  dataset: "e.g. raw.bls.qcew",
  table: "every table",
};
/** How many id segments a level's rows are keyed by: a layer is `raw`, a table `raw.bls.qcew.x`. */
export const DEPTH: Readonly<Record<Level, number>> = { layer: 1, source: 2, dataset: 3, table: 4 };
/** The first level whose rows sit inside a scope this many segments deep. */
export const below = (depth: number): Level =>
  LEVELS.find(({ value }) => DEPTH[value] > depth)?.value ?? "table";

/** Rows with fewer files than this draw their dots only: a density of four points is noise. */
export const MIN_VIOLIN = 5;
/** Past this many table rows, each dataset's tables under MIN_VIOLIN files fold into one row. */
export const MAX_TABLE_ROWS = 24;
/**
 * The kernel's bandwidth and the density grid's coarsest step, in decades: one bandwidth for every
 * row, and a step fine enough that a tight row still gets RESOLUTION points across its outline.
 */
export const BANDWIDTH = 0.08;
const [STEP, RESOLUTION] = [0.02, 40];
/** Below this share of its row's peak the outline breaks, so a gap between clusters reads as one. */
const FLOOR = 0.01;
/**
 * A run of the outline that never rises past this share of its row's peak is not drawn: at a few
 * pixels thick it reads as a dash, a third kind of mark, and the row's dots already show its files.
 */
const RUN_MIN = 0.1;
/**
 * In relative mode the axis reaches as far as this share of each violin row's files lie from its
 * median, so the rows' bulk sets the scale and a lone extreme file is pinned to the axis's edge.
 */
const REACH_QUANTILE = 0.95;

/** What the reader chose: the plotted value, the grouping level, the position and the scope. */
export interface Choice {
  readonly variable: Variable;
  readonly level: Level;
  readonly position: Position;
  /** The schema node the chart shows: the focus, or a focused table's dataset. */
  readonly scope: SchemaNode;
}

export interface Placed {
  readonly file: DataFile;
  /** The chosen variable in real units. */
  readonly value: number;
  /**
   * Where it is plotted: the value, or in relative mode the value divided by its row's median (by
   * its own table's median in a folded row, whose pooled median describes no one table).
   */
  readonly x: number;
  /** Vertical offset in [-1, 1] of half the band: inside the violin's outline at this x. */
  readonly dy: number;
  /** The row's density at this file, 0..1 of its peak (0 in a dot-only row): how crowded it is. */
  readonly local: number;
}

/** A row's spread of the chosen variable, in real units (`bytes` is always the total on disk). */
export interface Stats {
  readonly min: number;
  readonly p10: number;
  readonly median: number;
  readonly p90: number;
  readonly max: number;
  readonly spread: number;
  readonly bytes: number;
}

export interface Row {
  /** The row's node id; a folded row is its dataset's id then ".~small". */
  readonly key: string;
  /**
   * group: a layer, source or dataset; table: one table; small: a dataset's tables of fewer than
   * MIN_VIOLIN files folded into one row.
   */
  readonly kind: "group" | "table" | "small";
  /** The node a click focuses: the row's own, or a folded row's dataset (which lists its tables). */
  readonly target: string;
  /** The label: `dim` is the scope-relative prefix, `strong` the row's own name. */
  readonly dim: string;
  /** `dim` for narrow pages: its first and last segments ("data…qcew."), so layers stay apart. */
  readonly short: string;
  readonly strong: string;
  /** The row's full name: its id, or "raw.bls.oews: 21 small tables". */
  readonly title: string;
  /** What the row is: "dataset in raw.bls", "21 tables with fewer than 5 files each, in raw.bls.oews". */
  readonly sub: string;
  /** The node's catalog comment headline, or "". */
  readonly comment: string;
  /** What a click does. */
  readonly hint: string;
  readonly tables: number;
  /**
   * What the row holds, in the tooltip's shared order: its node's Tables, On disk, Rows, Columns
   * and Files, or for a folded row (which is no one node) Tables, On disk and Files summed over it.
   */
  readonly held: readonly Fact[];
  readonly paint: Paint;
  /** Every file of the row, sorted by plotted x ascending. */
  readonly placed: readonly Placed[];
  readonly stats: Stats;
  /** Whether the row draws a violin (at least MIN_VIOLIN files, not folded) or only its dots. */
  readonly violin: boolean;
  /**
   * The outline as runs of [plotted x, density scaled to 0..1], cut at the row's smallest and
   * largest file and broken wherever the density falls under FLOOR, leaving out any run that never
   * reaches RUN_MIN (its files show as dots alone); empty for dot-only rows.
   */
  readonly density: readonly (readonly (readonly [number, number])[])[];
}

export interface View {
  readonly rows: readonly Row[];
  readonly domain: readonly [number, number];
  readonly ticks: readonly number[];
  /** The reference line: the target file size, or 1× in relative mode; none for rows per file. */
  readonly rules: readonly { readonly x: number; readonly label: string }[];
  readonly axisLabel: string;
  /** How many files lie beyond the axis (relative mode only): drawn as arrowheads at its edge. */
  readonly pinned: number;
  readonly summary: {
    readonly files: number;
    readonly tables: number;
    readonly bytes: number;
    readonly small: number;
    /** Tables in the scope stored inline in the catalog: they have no files to plot. */
    readonly inline: number;
  };
}

/** A value of the chosen variable in real units: "1.86 MB", "12,345". */
export function formatValue(variable: Variable, v: number): string {
  return variable === "bytes" ? formatBytes(v) : formatCount(Math.round(v));
}

/** A row's median, or "—" for a folded row: a median pooled over unrelated tables describes none. */
export function formatMedian(variable: Variable, row: Row): string {
  return row.kind === "small" ? "—" : formatValue(variable, row.stats.median);
}

/**
 * A row's p90 ÷ p10 ratio ("1.3×", "63×", "1,063×"). "—" for rows that draw no p10–p90 bar: under
 * MIN_VIOLIN files there is no spread to speak of, and a folded row pools unrelated small tables.
 */
export function formatSpread(row: Row): string {
  return row.violin ? formatRatio(row.stats.spread) : "—";
}

/** Axis ticks: round bytes, compact row counts, or a ratio to the median (1/100×, 1×, 100×). */
export function formatTick(choice: Choice): (v: number) => string {
  if (choice.position === "relative") return formatRatioShort;
  return choice.variable === "bytes" ? formatBytesShort : formatCompactShort;
}

/** A deterministic pseudo-random number in [-1, 1] per file id, so dots hold still across renders. */
const jitter = (id: number) => ((Math.imul(id + 1, 0x9e3779b1) >>> 0) / 2 ** 32) * 2 - 1;

/** The p-quantile of ascending `sorted`, interpolated linearly; 0 for none. */
function quantile(sorted: readonly number[], p: number): number {
  const h = (sorted.length - 1) * p;
  const i = Math.floor(h);
  const a = sorted[i] ?? 0;
  return a + ((sorted[Math.min(i + 1, sorted.length - 1)] ?? a) - a) * (h - i);
}

/**
 * Groups the scope's files into rows at the chosen level and lays out each row's violin: a Gaussian
 * kernel density of log10(plotted x) with one fixed bandwidth (so shapes compare across rows),
 * scaled to its own peak (so a 7-file row is as tall as a 1,336-file one), and each file's dot
 * jittered within the outline at its x ("sina"). `files` is every plottable file in the lake.
 */
export function buildView(lake: Lake, files: readonly DataFile[], choice: Choice): View {
  const { variable, level, position, scope } = choice;
  const depth = DEPTH[level];
  const there = scope.path.length;
  const valueOf = (file: DataFile) => (variable === "bytes" ? file.bytes : file.rows);
  const tableOf = (file: DataFile) => `${file.schema}.${file.table}`;
  const scoped = files.filter((file) => within(file.schema, scope.id));

  // Each table's files, for folding and for a folded file's own median.
  const perTable = new Map<string, number[]>();
  for (const file of scoped)
    perTable.set(tableOf(file), (perTable.get(tableOf(file)) ?? []).concat(valueOf(file)));
  const tableMedian = new Map(
    [...perTable].map(([key, values]) => [
      key,
      quantile(
        values.toSorted((a, b) => a - b),
        0.5,
      ),
    ]),
  );
  // Table rows fold their small tables only when listing every table would be a wall of rows. A
  // dataset's single small table keeps its own row: "1 small tables" says less than its name. The
  // scoped dataset itself never folds, so a click on a folded row always lists its tables.
  const smallTables = new Map<string, number>();
  if (level === "table" && perTable.size > MAX_TABLE_ROWS)
    for (const [key, values] of perTable) {
      const schema = key.slice(0, key.lastIndexOf("."));
      if (values.length < MIN_VIOLIN && schema.split(".").length > there)
        smallTables.set(schema, (smallTables.get(schema) ?? 0) + 1);
    }
  const folds = (file: DataFile) =>
    (smallTables.get(file.schema) ?? 0) > 1 &&
    (perTable.get(tableOf(file))?.length ?? 0) < MIN_VIOLIN;

  const groups = new Map<string, { kind: Row["kind"]; parts: string[]; files: DataFile[] }>();
  for (const file of scoped) {
    const schema = file.schema.split(".");
    const [key, kind, parts]: [string, Row["kind"], string[]] =
      level !== "table"
        ? [schema.slice(0, depth).join("."), "group", schema.slice(0, depth)]
        : folds(file)
          ? [`${file.schema}.~small`, "small", schema]
          : [tableOf(file), "table", [...schema, file.table]];
    const group = groups.get(key) ?? { kind, parts, files: [] };
    group.files.push(file);
    groups.set(key, group);
  }

  const rows: Row[] = [...groups].map(([key, { kind, parts, files: own }]) => {
    const sorted = own.map(valueOf).sort((a, b) => a - b);
    const n = sorted.length;
    const [p10, median, p90] = [
      quantile(sorted, 0.1),
      quantile(sorted, 0.5),
      quantile(sorted, 0.9),
    ];
    const tables = new Set(own.map(tableOf)).size;
    const scale = (file: DataFile) =>
      position === "actual"
        ? 1
        : kind === "small"
          ? (tableMedian.get(tableOf(file)) ?? median)
          : median;
    const points = own
      .map((file) => ({ file, value: valueOf(file), x: valueOf(file) / scale(file) }))
      .sort((a, b) => a.x - b.x);

    // The density on a grid in log10 space, cut at the smallest and largest file (so the outline
    // never claims a file that isn't there) but at least 0.06 decades wide (so identical files
    // still draw a sliver), normalised to its own peak.
    const violin = kind !== "small" && n >= MIN_VIOLIN;
    const logs = points.map((p) => Math.log10(p.x));
    const [first, last] = [logs[0] ?? 0, logs[n - 1] ?? 0];
    const [lo, hi] = [
      Math.min(first, (first + last) / 2 - 0.03),
      Math.max(last, (first + last) / 2 + 0.03),
    ];
    const step = Math.min(STEP, (hi - lo) / RESOLUTION);
    const steps = violin ? Math.ceil((hi - lo) / step) + 1 : 0;
    const grid = Array.from({ length: steps }, (_, i) => Math.min(lo + i * step, hi));
    const raw = grid.map((g) =>
      logs.reduce((sum, l) => sum + Math.exp(-0.5 * ((g - l) / BANDWIDTH) ** 2), 0),
    );
    const peak = Math.max(...raw);
    const runs: [number, number][][] = [];
    // Each run closes to a point one grid step past its ends: a taper, not a flat cut.
    raw.forEach((d, i) => {
      const g = grid[i] ?? 0;
      if (d / peak < FLOOR) return;
      if ((raw[i - 1] ?? 0) / peak < FLOOR) runs.push([[10 ** (g - step), 0]]);
      runs.at(-1)?.push([10 ** g, d / peak]);
      if ((raw[i + 1] ?? 0) / peak < FLOOR) runs.at(-1)?.push([10 ** (g + step), 0]);
    });
    const density = runs.filter((run) => run.some(([, d]) => d >= RUN_MIN));
    const at = (l: number) => {
      const t = (l - lo) / step;
      const i = Math.floor(t);
      const a = raw[i] ?? 0;
      return (a + ((raw[i + 1] ?? a) - a) * (t - i)) / peak;
    };
    // Sina: a file's dot spreads as far as the outline is thick at its value, but at least a quarter
    // of the band, and never onto the centre line: a lone file in a thin tail stands clear of the
    // outline and of the p10–p90 bar.
    const placed = points.map((p, i) => {
      const local = violin ? at(logs[i] ?? 0) : 0;
      const j = jitter(p.file.id);
      const reach = Math.max(0.9 * local, 0.25);
      const dy = violin ? (j < 0 ? -1 : 1) * (0.1 + Math.abs(j) * (reach - 0.1)) : j * 0.35;
      return { ...p, local, dy };
    });

    // The label's prefix is the row's path below the scope: its dataset for a folded row (then
    // ": "), the path above its own name otherwise (then ".").
    const dataset = parts.join(".");
    const node = kind === "small" ? lake.byId.get(dataset) : lake.byId.get(key);
    const relative = parts.slice(Math.min(there, parts.length - 1));
    const [prefix, separator, strong] =
      kind === "small"
        ? [parts.slice(there), ": ", `${String(tables)} small tables`]
        : [relative.slice(0, -1), ".", relative.at(-1) ?? key];
    const label = (segments: readonly string[]) =>
      segments.length === 0 ? "" : `${segments.join(".")}${separator}`;
    const dim = label(prefix);
    const bytes = own.reduce((sum, file) => sum + file.bytes, 0);
    return {
      key,
      kind,
      target: kind === "small" ? dataset : key,
      dim,
      short: prefix.length > 2 ? `${prefix[0] ?? ""}…${prefix.at(-1) ?? ""}${separator}` : dim,
      strong,
      title: kind === "small" ? `${dataset}: ${strong}` : key,
      sub:
        kind === "small"
          ? `${String(tables)} tables with fewer than ${String(MIN_VIOLIN)} files each, in ${dataset}`
          : node === undefined
            ? ""
            : kindLine(node),
      comment: kind === "small" ? "" : (node?.comment.headline ?? ""),
      hint:
        kind === "small"
          ? "Click to list these tables"
          : kind === "table"
            ? "Click to select this table"
            : `Click to open ${key}`,
      tables,
      held:
        kind === "small" || node === undefined
          ? [
              { label: "Tables", value: formatCount(tables) },
              { label: "On disk", value: formatBytes(bytes) },
              { label: "Files", value: formatCount(n) },
            ]
          : nodeFacts(node),
      paint: node?.paint ?? lake.paint([]),
      placed,
      stats: {
        min: sorted[0] ?? 0,
        p10,
        median,
        p90,
        max: sorted[n - 1] ?? 0,
        spread: p90 / p10,
        bytes,
      },
      violin,
      density,
    };
  });
  rows.sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));

  // Actual values share one domain over the whole lake, so a change of focus never moves the axis.
  // Relative values centre on 1× and reach as far as REACH_QUANTILE of every violin row's files
  // lie from its median, and every file of a dot-only row (a handful per table, each its own dot,
  // folded rows included as each file sits against its own table's median): a violin's lone
  // extreme file never squeezes the rest into slivers. At least 2× either way, so the axis always
  // has 1/2×, 1× and 2× to read by.
  const all = files.map(valueOf);
  const [min, max] = [Math.min(...all), Math.max(...all)];
  const far = (p: Placed) => Math.abs(Math.log10(p.x));
  const reach = Math.max(
    Math.log10(2),
    ...rows.map((row) =>
      quantile(
        row.placed.map(far).sort((a, b) => a - b),
        row.violin ? REACH_QUANTILE : 1,
      ),
    ),
  );
  const target = lake.targetFileSize;
  const domain: readonly [number, number] =
    position === "relative"
      ? [10 ** -(reach + 0.15), 10 ** (reach + 0.15)]
      : variable === "bytes"
        ? [min / 2, Math.max(max * 2, target * 1.25)]
        : [min / 2, max * 2];
  // Decades, or 1-2-5 steps when fewer than four decades fit: a narrow relative axis still gets a
  // scale to read distances from 1× by.
  const inside = (t: number) => t >= domain[0] && t <= domain[1];
  const tens = decades(...domain).filter(inside);
  const ticks =
    tens.length >= 4
      ? tens
      : decades(domain[0] / 10, domain[1] * 10)
          .flatMap((t) => [t, 2 * t, 5 * t])
          .filter(inside);

  return {
    rows,
    domain,
    ticks,
    rules:
      position === "relative"
        ? [{ x: 1, label: "median" }]
        : variable === "bytes"
          ? [{ x: target, label: `target ${formatBytesShort(target)}` }]
          : [],
    axisLabel: `${variable === "bytes" ? "File size" : "Rows per file"}${position === "relative" ? " ÷ row median" : ""} (log scale)`,
    pinned: rows.reduce(
      (n, row) => n + (row.kind === "small" ? 0 : row.placed.filter((p) => !inside(p.x)).length),
      0,
    ),
    summary: {
      files: scoped.length,
      tables: perTable.size,
      bytes: scoped.reduce((sum, file) => sum + file.bytes, 0),
      small: scoped.filter((file) => file.bytes < target / 10).length,
      inline: lake.tables.filter((t) => t.totals.files === 0 && within(t.id, scope.id)).length,
    },
  };
}
