import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { ink, palette } from "../../../palette";
import { MANUFACTURING, PRIVATE, loadMonthly, pearson } from "../data";

/** The months a diffusion index compares: 1, 3 and 6 are seasonally adjusted, 12 is not. */
export type Span = 1 | 3 | 6 | 12;
export const SPANS: readonly Span[] = [1, 3, 6, 12];
/** The two industry sets BLS publishes diffusion indexes for; manufacturing sits inside total private. */
export type Industry = typeof PRIVATE | typeof MANUFACTURING;
export const INDUSTRY_NAMES: Readonly<Record<Industry, string>> = {
  [PRIVATE]: "Total private",
  [MANUFACTURING]: "Manufacturing",
};
/** How a month is drawn: the 2020-21 pandemic swing, the narrow growth from 2024 on, or the rest. */
export type Period = "pandemic" | "recent" | "other";
export const RECENT_FROM = 2024;

/** Colour is the period, the same in both panels. 2020-21 is blue as in the downturns above, where yellow is 2007-14. */
export const PAINT: Readonly<Record<Period, string>> = {
  pandemic: palette.categorical[0],
  recent: palette.categorical[2],
  other: ink.mixed,
};
/** Both panels share the index's vertical scale, so a month sits at one height in each. */
export const PLOT = { top: 8, bottom: 24, height: 300 } as const;

export interface Month {
  /** Months since January of year 0. */
  readonly month: number;
  readonly year: number;
  /** Fractional year at the month's middle, the time axis. */
  readonly t: number;
  readonly period: Period;
  /** One of the two newest months, which the next two releases revise. */
  readonly preliminary: boolean;
  /** Diffusion index by span, 0-100: the percent of industries adding jobs plus half of those unchanged. */
  readonly index: Readonly<Record<Span, number>>;
  /**
   * Average monthly change in the industry set's jobs over the span ending this month: adjusted
   * employment for 1, 3 and 6 months, unadjusted for 12, to match the index.
   */
  readonly change: Readonly<Record<Span, number>>;
}

export type Breadth = Readonly<Record<Industry, readonly Month[]>>;

/**
 * Every diffusion row (both industry sets, all four spans, 20 KB) beside the jobs change over the
 * same span from the shared monthly read; a month whose span reaches before 1990 is dropped.
 */
export async function loadBreadth(): Promise<Breadth> {
  const [jobs, rows] = await Promise.all([
    loadMonthly(),
    query<{
      industry: Utf8;
      month: Int32;
      preliminary: Bool;
      d1: Float64;
      d3: Float64;
      d6: Float64;
      d12: Float64;
    }>(`select industry_code as industry, (year(date) * 12 + month(date) - 1)::int as month,
  preliminary, diffusion_index_1_month as d1, diffusion_index_3_month as d3,
  diffusion_index_6_month as d6, diffusion_index_12_month as d12
from lake.data.bls.ces.diffusion
order by industry, date`),
  ]);
  const level = new Map(
    jobs.map((r) => [`${r.code} ${String(r.adjusted)} ${String(r.month)}`, r.jobs]),
  );
  const breadth: Record<Industry, Month[]> = { [PRIVATE]: [], [MANUFACTURING]: [] };
  for (const r of rows) {
    const industry =
      r.industry === PRIVATE || r.industry === MANUFACTURING ? r.industry : undefined;
    if (industry === undefined) continue;
    const at = (adjusted: boolean, back: number) =>
      level.get(`${industry} ${String(adjusted)} ${String(r.month - back)}`);
    const [now, now12] = [at(true, 0), at(false, 0)];
    const [b1, b3, b6, b12] = [at(true, 1), at(true, 3), at(true, 6), at(false, 12)];
    if (
      now === undefined ||
      now12 === undefined ||
      b1 === undefined ||
      b3 === undefined ||
      b6 === undefined ||
      b12 === undefined
    )
      continue;
    const year = Math.floor(r.month / 12);
    breadth[industry].push({
      month: r.month,
      year,
      t: (r.month + 0.5) / 12,
      period:
        year >= RECENT_FROM ? "recent" : year === 2020 || year === 2021 ? "pandemic" : "other",
      preliminary: r.preliminary,
      index: { 1: r.d1, 3: r.d3, 6: r.d6, 12: r.d12 },
      change: { 1: now - b1, 3: (now - b3) / 3, 6: (now - b6) / 6, 12: (now12 - b12) / 12 },
    });
  }
  if (breadth[PRIVATE].length === 0 || breadth[MANUFACTURING].length === 0)
    throw new Error("lake.data.bls.ces.diffusion returned no months for one of its industry sets");
  return breadth;
}

/** The plain-words span: "1-month", "12-month". */
export const spanLabel = (span: Span): string => `${String(span)}-month`;

export interface Scale {
  /** The x domain: every month outside the pandemic swing, padded. */
  readonly lo: number;
  readonly hi: number;
  /** r of index against change over the months outside 2020-21. */
  readonly r: number;
}

/** The scatter's x range and fit for one industry and span. */
export function scaleOf(months: readonly Month[], span: Span): Scale {
  const steady = months.filter((m) => m.period !== "pandemic");
  const xs = steady.map((m) => m.change[span]);
  const [min, max] = [Math.min(...xs), Math.max(...xs)];
  const pad = (max - min) * 0.04;
  return {
    lo: min - pad,
    hi: max + pad,
    r: pearson(steady.map((m) => [m.change[span], m.index[span], 1] as const)),
  };
}
