import type { Bool, Float64, Int32, Utf8 } from "apache-arrow";
import { scaleLinear } from "d3-scale";
import { query } from "../../../access";
import { ink, palette } from "../../../palette";
import { loadMonthly } from "../data";
import { formatMonth } from "../format";

/** The months a diffusion index compares: 1, 3 and 6 are seasonally adjusted, 12 is not. */
export type Span = 1 | 3 | 6 | 12;
export const SPANS: readonly Span[] = [1, 3, 6, 12];
/** The plain-words span: "1-month", "12-month". */
export const spanLabel = (span: Span): string => `${String(span)}-month`;
/** What `change` holds for a span: "Jobs added a month, 3-month average". */
export const changeLabel = (span: Span): string =>
  `Jobs added a month${span === 1 ? "" : `, ${spanLabel(span)} average`}`;

/** Colour is the period, the same in both panels, in the order the dots are drawn: grey underneath. */
export const PERIODS = {
  other: { label: "Other months", paint: ink.mixed },
  // Blue as in the downturns above, where orange is 2007-14.
  pandemic: { label: "2020–21", paint: palette.categorical[0] },
  recent: { label: "Last 3 years", paint: palette.categorical[3] },
} as const;

/** Both panels share the index's vertical scale, so a month sits at one height in each. */
export const HEIGHT = 320;
export const y = scaleLinear()
  .domain([0, 100])
  .range([HEIGHT - 44, 8]);

export interface Month {
  readonly industry: string;
  /** Months since January of year 0. */
  readonly month: number;
  readonly year: number;
  /** "Nov 2026 (preliminary)". */
  readonly name: string;
  readonly period: keyof typeof PERIODS;
  /** One of the two newest months, which the next two releases revise. */
  readonly preliminary: boolean;
  /** Diffusion index by span, 0-100: the percent of industries adding jobs plus half of those unchanged. */
  readonly index: Readonly<Record<Span, number>>;
  /** Average monthly change in the industry's jobs over the span, adjusted where the index is. */
  readonly change: Readonly<Record<Span, number>>;
}

/** Every month's diffusion indexes, for total private and for manufacturing, beside its change in jobs. */
export async function loadBreadth(): Promise<readonly Month[]> {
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
order by date`),
  ]);
  const levels = new Map(jobs.map((r) => [[r.code, r.adjusted, r.month].join(), r.jobs]));
  const newest = rows.at(-1)?.month ?? 0;
  return rows.map(({ industry, month, preliminary, d1, d3, d6, d12 }) => {
    const year = Math.floor(month / 12);
    const change = (span: Span) => {
      const now = levels.get([industry, span !== 12, month].join());
      const before = levels.get([industry, span !== 12, month - span].join());
      if (now === undefined || before === undefined)
        throw new Error(`no jobs for ${industry} over the ${spanLabel(span)} span`);
      return (now - before) / span;
    };
    return {
      industry,
      month,
      year,
      name: `${formatMonth(month)}${preliminary ? " (preliminary)" : ""}`,
      period:
        year === 2020 || year === 2021 ? "pandemic" : month > newest - 36 ? "recent" : "other",
      preliminary,
      index: { 1: d1, 3: d3, 6: d6, 12: d12 },
      change: { 1: change(1), 3: change(3), 6: change(6), 12: change(12) },
    };
  });
}
