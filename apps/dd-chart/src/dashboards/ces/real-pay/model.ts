import { PRIVATE, loadAnnual, shortName } from "../data";
import { formatPercent } from "../format";

/** One industry's year, for its production and nonsupervisory employees. */
export interface Year {
  readonly year: number;
  /** Average hourly earnings in constant 1982-84 dollars (CPI-W). */
  readonly hourly: number;
  readonly hours: number;
  /** Average weekly earnings in constant 1982-84 dollars (CPI-W). */
  readonly weekly: number;
  /** Average hourly earnings in that year's dollars. */
  readonly nominal: number;
  /** Production and nonsupervisory jobs. */
  readonly jobs: number;
  /** The real figures average eleven months: October was never collected (2025). */
  readonly omitOctober: boolean;
}

interface Series {
  readonly code: string;
  readonly name: string;
  /** Consecutive years, oldest first. */
  readonly years: readonly Year[];
}

export interface RealPay {
  readonly total: Series;
  /** The ten private supersectors, by their real weekly pay's change from `base` to the last year, most gained first. */
  readonly sectors: readonly Series[];
  /** The year total private's real weekly pay peaked: every index here is 100 there. */
  readonly base: Year;
  /** Total private's lowest real hourly pay. */
  readonly trough: Year;
  /** The first year after the trough whose real hourly pay is above the base year's, if any. */
  readonly regained: Year | undefined;
  readonly first: Year;
  readonly last: Year;
}

/** `value` as an index of `of` = 100. */
export const index = (value: number, of: number): number => (100 * value) / of;

/** A year of a series, if it has one. */
export const at = (series: Series, year: number): Year | undefined =>
  series.years.find((y) => y.year === year);

/** A share as a whole percent, to a tenth under 1%: "22%", "0.4%". */
export const formatShare = (share: number): string => formatPercent(share, share < 0.0095 ? 1 : 0);

/** A change as a whole percent with "more" or "less": "7% more", "2% less". */
export const formatMoreLess = (to: number, from: number): string => {
  const pct = Math.round(100 * (to / from - 1));
  return pct === 0 ? "the same" : `${String(Math.abs(pct))}% ${pct > 0 ? "more" : "less"}`;
};

/** Total private and the ten private supersectors, every year all their production pay exists (1964 on). */
export async function loadRealPay(): Promise<RealPay> {
  const byCode = new Map<string, { name: string; years: Year[] }>();
  for (const r of await loadAnnual()) {
    if (r.code !== PRIVATE && r.level !== 2) continue;
    const [hourly, hours, weekly, nominal, jobs] = [
      r.productionRealHourly,
      r.productionHours,
      r.productionRealWeekly,
      r.productionHourly,
      r.production,
    ];
    if (hourly === null || hours === null || weekly === null || nominal === null || jobs === null)
      continue;
    const entry = byCode.get(r.code) ?? { name: shortName(r.code, r.name), years: [] };
    entry.years.push({
      year: r.year,
      hourly,
      hours,
      weekly,
      nominal,
      jobs,
      omitOctober: r.omitOctober,
    });
    byCode.set(r.code, entry);
  }
  const all: Series[] = [...byCode].map(([code, { name, years }]) => ({ code, name, years }));
  const total = all.find((s) => s.code === PRIVATE);
  const first = total?.years[0];
  const last = total?.years.at(-1);
  if (total === undefined || first === undefined || last === undefined)
    throw new Error("lake.data.bls.ces.annual has no production-worker pay for total private");
  const base = total.years.reduce((a, b) => (b.weekly > a.weekly ? b : a));
  const trough = total.years.reduce((a, b) => (b.hourly < a.hourly ? b : a));
  const regained = total.years.find((y) => y.year > trough.year && y.hourly > base.hourly);
  const change = (s: Series): number => {
    const from = at(s, base.year);
    const to = s.years.at(-1);
    return from === undefined || to === undefined ? -Infinity : to.weekly / from.weekly;
  };
  const sectors = all
    .filter((s) => s.code !== PRIVATE && at(s, base.year) !== undefined)
    .toSorted((a, b) => change(b) - change(a));
  return { total, sectors, base, trough, regained, first, last };
}
