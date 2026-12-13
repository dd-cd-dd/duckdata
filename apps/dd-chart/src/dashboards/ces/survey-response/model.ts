import type { Float64, Int32, Utf8 } from "apache-arrow";
import { query } from "../../../access";
import { formatPercent } from "../format";

/**
 * The four rates of collection_rates: the share of the sample collected by the first print (c1)
 * and by the first and second revisions a month and two months later (c2, c3), all for total
 * nonfarm; and the private response rate at the third closing (rr), whose denominator keeps
 * refusals in, so it is lower and is not the same measure.
 */
export type Measure = "c1" | "c2" | "c3" | "rr";
export const MEASURES: readonly Measure[] = ["c1", "c2", "c3", "rr"];

/**
 * A month's rate in percent, or why it has none: "pending" after the measure's last published
 * month (not closed yet), "before" ahead of its first, "missing" inside its run (BLS published
 * none: the survey's first months, and the 2025 lapse in appropriations).
 */
export type Rate = number | "pending" | "before" | "missing";

export interface Month {
  /** Months since January of year 0: year × 12 + (month − 1). Consecutive across `months`. */
  readonly index: number;
  readonly rates: Readonly<Record<Measure, Rate>>;
  /**
   * Each rate's mean over the 12 months ending here, where this month has one (so a gap stays a
   * gap) and at least 6 of the 12 do.
   */
  readonly smooth: Readonly<Record<Measure, number | undefined>>;
}

/** A month and a value at it, for annotations. */
interface Mark {
  readonly index: number;
  readonly pct: number;
}

export interface Survey {
  /** Every month from the table's first to its last, gaps included. */
  readonly months: readonly Month[];
  /** The highest 12-month first-closing average, at the month that ends it. */
  readonly peak: Mark;
  /** The lowest 12-month final-closing average. */
  readonly sag: Mark;
  /** The 12-month first-closing average at its last published month. */
  readonly recent: Mark;
  /** The 12-month final-closing average at its last published month. */
  readonly recentFinal: number;
  /** The highest 12-month response-rate average, and the latest. */
  readonly responsePeak: Mark;
  readonly responseRecent: Mark;
  /** Mean absolute change in the first-closing rate between consecutive months, last 5 years. */
  readonly jitter: number;
  /** Months inside the first-closing run with no first-closing rate: the first print never came. */
  readonly unprinted: readonly number[];
}

export const yearOf = (index: number): number => Math.floor(index / 12);

/** A rate already in percent, to one decimal as BLS publishes it: "62.3%". */
export const pct = (value: number): string => formatPercent(value / 100);

/**
 * The whole table, 551 months × four rates (13 KB), unpivoted so that a null is an absent row:
 * which absence it is (pending, before, missing) is decided here from where it falls.
 */
export async function loadSurvey(): Promise<Survey> {
  const rows = await query<{ month: Int32; measure: Utf8; value: Float64 }>(
    `select (year(date) * 12 + month(date) - 1)::int as month, measure, value
from (unpivot (select date,
    collection_rate_first_closing_pct as c1, collection_rate_second_closing_pct as c2,
    collection_rate_third_closing_pct as c3, private_response_rate_third_closing_pct as rr
  from lake.data.bls.ces.collection_rates)
  on c1, c2, c3, rr into name measure value value)
order by month`,
  );
  const published = new Map<Measure, Map<number, number>>(MEASURES.map((m) => [m, new Map()]));
  for (const row of rows) {
    const measure = MEASURES.find((m) => m === row.measure);
    if (measure === undefined) throw new Error(`collection_rates: unknown measure ${row.measure}`);
    published.get(measure)?.set(row.month, row.value);
  }
  const indexes = rows.map((row) => row.month);
  if (indexes.length === 0) throw new Error("collection_rates returned no rows");
  const [start, end] = [Math.min(...indexes), Math.max(...indexes)];
  const span = (m: Measure): [number, number] => {
    const keys = [...(published.get(m)?.keys() ?? [])];
    return [Math.min(...keys), Math.max(...keys)];
  };
  const spans = new Map(MEASURES.map((m) => [m, span(m)]));
  const rate = (m: Measure, i: number): Rate => {
    const value = published.get(m)?.get(i);
    if (value !== undefined) return value;
    const [first, last] = spans.get(m) ?? [start, end];
    return i > last ? "pending" : i < first ? "before" : "missing";
  };
  /** Mean of `m`'s published values over months `from`..`to`, if at least `need` have one. */
  const mean = (m: Measure, from: number, to: number, need: number): number | undefined => {
    const values: number[] = [];
    for (let i = from; i <= to; i++) {
      const v = published.get(m)?.get(i);
      if (v !== undefined) values.push(v);
    }
    return values.length >= need ? values.reduce((a, b) => a + b, 0) / values.length : undefined;
  };
  const smooth = (m: Measure, i: number): number | undefined =>
    published.get(m)?.has(i) === true ? mean(m, i - 11, i, 6) : undefined;
  const months: Month[] = Array.from({ length: end - start + 1 }, (_, k) => {
    const i = start + k;
    return {
      index: i,
      rates: { c1: rate("c1", i), c2: rate("c2", i), c3: rate("c3", i), rr: rate("rr", i) },
      smooth: {
        c1: smooth("c1", i),
        c2: smooth("c2", i),
        c3: smooth("c3", i),
        rr: smooth("rr", i),
      },
    };
  });
  /** The month whose 12-month mean of `m` is highest (sign 1) or lowest (sign −1). */
  const extreme = (m: Measure, sign: 1 | -1): Mark => {
    let best: Mark | undefined;
    for (const month of months) {
      // A full year's window only, so the survey's first months cannot win on a few.
      const v =
        month.smooth[m] === undefined ? undefined : mean(m, month.index - 11, month.index, 11);
      if (v !== undefined && (best === undefined || sign * (v - best.pct) > 0))
        best = { index: month.index, pct: v };
    }
    if (best === undefined) throw new Error(`collection_rates: no full year of ${m}`);
    return best;
  };
  /** The 12-month mean of `m` at its last published month. */
  const latest = (m: Measure): Mark => {
    const month = months.findLast((mo) => mo.smooth[m] !== undefined);
    const v = month?.smooth[m];
    if (month === undefined || v === undefined) throw new Error(`collection_rates: no ${m}`);
    return { index: month.index, pct: v };
  };
  const [c1First, c1Last] = spans.get("c1") ?? [start, end];
  const steps = months.slice(-60).flatMap((m) => {
    const [a, b] = [published.get("c1")?.get(m.index - 1), published.get("c1")?.get(m.index)];
    return a === undefined || b === undefined ? [] : [Math.abs(b - a)];
  });
  return {
    months,
    peak: extreme("c1", 1),
    sag: extreme("c3", -1),
    recent: latest("c1"),
    recentFinal: latest("c3").pct,
    responsePeak: extreme("rr", 1),
    responseRecent: latest("rr"),
    jitter: steps.reduce((a, b) => a + b, 0) / Math.max(1, steps.length),
    unprinted: months
      .filter((m) => m.rates.c1 === "missing" && m.index > c1First && m.index < c1Last)
      .map((m) => m.index),
  };
}
