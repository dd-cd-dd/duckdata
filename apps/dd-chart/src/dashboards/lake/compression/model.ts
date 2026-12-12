import { formatBytes, formatRatio, formatRatioShort, formatShare } from "../format";
import { within, type LakeNode } from "../hierarchy";
import type { FooterSample } from "./load";

export type Mode = "dataset" | "table";

/** One bubble: a table, or a dataset summed over its measured tables. */
export interface CompressionPoint {
  /** The node id: "raw.bls.qcew", "raw.bls.qcew.qtrly_singlefile". */
  readonly key: string;
  readonly node: LakeNode;
  /** The dataset id: the point's own key for a dataset, its parent's for a table. */
  readonly dataset: string;
  /** On-disk bytes of every live data file of the measured tables. */
  readonly bytes: number;
  /** Encoded page bytes before Snappy over bytes after it, from the sampled footers. */
  readonly ratio: number;
  /** Share of the encoded bytes Snappy saves: 1 − 1/ratio. */
  readonly saved: number;
  /** ≈ bytes before Snappy: on-disk bytes × ratio (file bytes include footers, so it is approximate). */
  readonly before: number;
  /**
   * Rows of the measured tables only, the divisor of the per-row size. A dataset's own row count,
   * inline tables included, is `node.totals.rows`: show that wherever rows are listed.
   */
  readonly measuredRows: number;
  readonly files: number;
  readonly sampledFiles: number;
}

export interface LakeTotals {
  readonly bytes: number;
  readonly before: number;
  readonly ratio: number;
  readonly saved: number;
}

/** The measured tables as bubbles, or summed into one bubble per dataset. */
export function toPoints(sample: FooterSample, mode: Mode): CompressionPoint[] {
  const measured = sample.tables.map(({ node, compressed, uncompressed, sampledFiles }) => {
    const ratio = uncompressed / compressed;
    const point: CompressionPoint = {
      key: node.id,
      node,
      dataset: node.parent.id,
      bytes: node.totals.bytes,
      ratio,
      saved: 1 - 1 / ratio,
      before: node.totals.bytes * ratio,
      measuredRows: node.totals.rows,
      files: node.totals.files,
      sampledFiles,
    };
    return { point, parent: node.parent };
  });
  if (mode === "table") return measured.map((m) => m.point);
  const datasets = new Map<string, CompressionPoint>();
  for (const { point: t, parent } of measured) {
    const acc = datasets.get(parent.id);
    datasets.set(
      parent.id,
      acc
        ? {
            ...acc,
            bytes: acc.bytes + t.bytes,
            before: acc.before + t.before,
            measuredRows: acc.measuredRows + t.measuredRows,
            files: acc.files + t.files,
            sampledFiles: acc.sampledFiles + t.sampledFiles,
          }
        : { ...t, key: parent.id, node: parent },
    );
  }
  return [...datasets.values()].map((d) => ({
    ...d,
    ratio: d.before / d.bytes,
    saved: 1 - d.bytes / d.before,
  }));
}

/** A bubble label's second line: "15.8 GB · 2.4×". */
export function labelDetail(p: CompressionPoint): string {
  return `${formatBytes(p.bytes)} · ${formatRatio(p.ratio)}`;
}

export function lakeTotals(points: readonly CompressionPoint[]): LakeTotals {
  const bytes = points.reduce((n, p) => n + p.bytes, 0);
  const before = points.reduce((n, p) => n + p.before, 0);
  return { bytes, before, ratio: before / bytes, saved: 1 - bytes / before };
}

/**
 * The bubbles worth naming without a hover, most important first (the placer drops the rest when
 * they collide): a selected table first; then every in-scope dataset, or every table of a focused
 * dataset; else, of the in-scope tables, the five largest, the four best compressed, and the three
 * worst compressed of at least 1 MB, one per dataset. `need` says which the placer may not drop
 * while it can find any room: the selected table first, then the must-haves, the largest bubble in
 * scope, the best compressed and the worst compressed (of at least 1 MB, when any is).
 */
export function labelCandidates(
  points: readonly CompressionPoint[],
  mode: Mode,
  scope: LakeNode,
  selected: string,
): { point: CompressionPoint; need: "selected" | "must" | "may" }[] {
  const inScope = points.filter((p) => within(p.key, scope.id));
  const bySize = inScope.toSorted((a, b) => b.bytes - a.bytes);
  const byRatio = inScope.toSorted((a, b) => b.ratio - a.ratio);
  const first = inScope.filter((p) => p.key === selected);
  const worst = inScope
    .filter((p) => p.bytes >= 1e6)
    .toSorted((a, b) => a.ratio - b.ratio)
    .filter((p, i, all) => all.findIndex((q) => q.dataset === p.dataset) === i)
    .slice(0, 3);
  const must = new Set([
    ...bySize.slice(0, 1),
    ...byRatio.slice(0, 1),
    ...(worst.length > 0 ? worst : byRatio.toReversed()).slice(0, 1),
  ]);
  return [
    ...new Set(
      mode === "dataset" || scope.level === "dataset"
        ? [...first, ...bySize]
        : [...first, ...bySize.slice(0, 5), ...byRatio.slice(0, 4), ...worst],
    ),
  ].map((point) => ({
    point,
    need: point.key === selected ? "selected" : must.has(point) ? "must" : "may",
  }));
}

export const MIN_RADIUS = 5;

/** The largest bubble's radius: 28 px across a full-width plot, down to 14 px on a phone. */
function largestRadius(plotWidth: number): number {
  return Math.min(28, Math.max(14, plotWidth / 36));
}

/** Round sizes for the floor, per decade: 1, 1.5, 2, 3, 5 and 7.5 MB, and so on. */
const ROUND_STEPS: readonly number[] = [1, 1.5, 2, 3, 5, 7.5, 10];

/**
 * The size at and below which every bubble is drawn at MIN_RADIUS, for the size key: where the
 * largest bubble at largestRadius puts MIN_RADIUS, moved to the nearest round size on a log scale,
 * so the largest radius moves by at most 14% and the key names a round threshold.
 */
export function floorBytes(maxBytes: number, plotWidth: number): number {
  const exact = maxBytes * (MIN_RADIUS / largestRadius(plotWidth)) ** 2;
  const decade = 10 ** Math.floor(Math.log10(exact));
  const off = (step: number) => Math.abs(Math.log((step * decade) / exact));
  return decade * ROUND_STEPS.reduce((best, step) => (off(step) < off(best) ? step : best));
}

/**
 * Bubble radius in pixels: area is linear in on-disk bytes above the floor, and every bubble at or
 * under it is drawn at MIN_RADIUS so the smallest stay visible. The largest shrinks with narrower
 * plots, so the few big ones do not pile on top of each other on a phone.
 */
export function bubbleRadius(bytes: number, maxBytes: number, plotWidth: number): number {
  return MIN_RADIUS * Math.sqrt(Math.max(1, bytes / floorBytes(maxBytes, plotWidth)));
}

export const RATIO_TICKS: readonly number[] = [1, 1.5, 2, 3, 5, 10];

const twoDecimals = new Intl.NumberFormat("en", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/**
 * The whole lake's ratio, to two decimals (1.95×): one decimal would round it onto 2× and lose the
 * comparison with the bubbles around the line. Every narrower scope uses formatRatio.
 */
export function formatLakeRatio(r: number): string {
  return `${twoDecimals.format(r)}×`;
}

/** The y tick at share saved `s`, with the ratio it stands for: 50% · 2× */
export function formatSavedTick(s: number): string {
  return `${formatShare(s, 1)} · ${formatRatioShort(Math.round(10 / (1 - s)) / 10)}`;
}
