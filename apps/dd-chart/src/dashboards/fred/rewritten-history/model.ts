import { MONTHS, formatCompact, formatCount, formatSigned } from "../format";
import type { History, Point, Rung } from "./load";

const DAY = 86_400_000;

/** How one rung's past differs from today's statement of the same dates. */
export interface Shift {
  readonly rung: Rung;
  /** Per shared date, (rung ÷ today − 1) as `value`, in date order. */
  readonly changes: readonly Point[];
  /** Dates both the rung and today hold a non-zero value for. */
  readonly shared: number;
  /** Median of (rung ÷ today − 1) over the shared dates: −0.19 is 19% below today's value. */
  readonly median: number;
  /** The shared date where the rung sat furthest from today, and by how much. */
  readonly widest: { readonly day: number; readonly change: number };
}

/** Every rung but today's, oldest first, against today's values. */
export function shifts(history: History): Shift[] {
  const today = history.rungs.at(-1) ?? history.rungs[0];
  const now = new Map(today.points.map((p) => [p.day, p.value]));
  return history.rungs.slice(0, -1).flatMap((rung) => {
    const changes = rung.points.flatMap((p) => {
      const v = now.get(p.day);
      return v === undefined || v === 0 ? [] : [{ day: p.day, value: p.value / v - 1 }];
    });
    const [head] = changes;
    if (head === undefined) return [];
    const sorted = changes.map((c) => c.value).sort((a, b) => a - b);
    const mid = sorted.length / 2;
    const median =
      sorted.length % 2 === 1
        ? (sorted[Math.floor(mid)] ?? 0)
        : ((sorted[mid - 1] ?? 0) + (sorted[mid] ?? 0)) / 2;
    const widest = changes.reduce((w, c) => (Math.abs(c.value) > Math.abs(w.value) ? c : w), head);
    return [
      {
        rung,
        changes,
        shared: changes.length,
        median,
        widest: { day: widest.day, change: widest.value },
      },
    ];
  });
}

export const toDate = (day: number): Date => new Date(day * DAY);
export const year = (day: number): number => toDate(day).getUTCFullYear();
/** The day's month, counted as year × 12 + month − 1. */
export const month = (day: number): number => year(day) * 12 + toDate(day).getUTCMonth();

/** "28 Dec 2012". */
export function formatDay(day: number): string {
  const d = toDate(day);
  return `${String(d.getUTCDate())} ${MONTHS[d.getUTCMonth()] ?? ""} ${String(d.getUTCFullYear())}`;
}
/** "+24%", "−19%", "−0.4%", "0%": two significant figures under 10%. */
export function formatChange(change: number): string {
  const pct = Math.abs(change * 100);
  return `${formatSigned(change * 100, pct >= 10 ? 0 : pct >= 1 ? 1 : 2)}%`;
}
/** An axis tick: "1,500", "10,000", "6M". */
export const formatTick = (v: number): string =>
  Math.abs(v) >= 100_000 ? formatCompact(v) : formatCount(v);
/** A value at a precision that separates close vintages: "465.9", "6,012", "218,000". */
export function formatValue(v: number): string {
  const abs = Math.abs(v);
  return v.toLocaleString("en-US", {
    maximumFractionDigits: abs >= 1000 ? 0 : abs >= 100 ? 1 : 2,
  });
}
