import { NONFARM, loadMonthly } from "../data";
import { formatYears } from "../format";

/** A run shorter than this many months below the running peak is a wobble, not a downturn. */
export const MIN_MONTHS_BELOW = 6;

/** One month of total nonfarm jobs, seasonally adjusted. */
export interface Month {
  /** Months since January of year 0, so months subtract to a span. */
  readonly month: number;
  readonly jobs: number;
}

/** One month of a downturn's track, counted from the peak it fell from. */
export interface TrackPoint {
  /** Months since the peak. */
  readonly t: number;
  /** Jobs as a fraction of the peak, less one: −0.063 is 6.3% below it. */
  readonly share: number;
  readonly jobs: number;
}

/**
 * A downturn: from a peak in jobs, through the months below it, to the first month back at or
 * above it (`regained`), or to the latest month while jobs are still below it.
 */
export interface Episode {
  /** The peak month's number, as a string. */
  readonly key: string;
  /** Peak year to recovery year, "2007–14"; "2025–" while still below the peak. */
  readonly label: string;
  readonly peak: Month;
  readonly trough: Month;
  readonly end: Month;
  readonly regained: boolean;
  /** Peak to end inclusive. */
  readonly track: readonly TrackPoint[];
  /** The trough's share of the peak, less one (negative). */
  readonly depth: number;
}

export interface Downturns {
  /** Every month BLS publishes, 1939 on, in order with no gaps. */
  readonly series: readonly Month[];
  readonly episodes: readonly Episode[];
}

/** Peak to end, in months. */
export const span = (e: Episode): number => e.end.month - e.peak.month;

/**
 * Every run of at least MIN_MONTHS_BELOW months below the running maximum of seasonally adjusted
 * total nonfarm jobs (unadjusted, every January would be one), as an episode from its peak.
 * Annual figures cannot stand in: peaks and troughs fall between years.
 */
export async function loadDownturns(): Promise<Downturns> {
  const series = (await loadMonthly()).filter((r) => r.code === NONFARM && r.adjusted);
  const episodes: Episode[] = [];
  let peak = 0;
  for (let i = 1; i < series.length; i++) {
    const top = series[peak];
    const here = series[i];
    if (top === undefined || here === undefined) break;
    if (here.jobs >= top.jobs) {
      peak = i;
      continue;
    }
    let end = i;
    while (end + 1 < series.length && (series[end]?.jobs ?? 0) < top.jobs) end++;
    const last = series[end] ?? here;
    const regained = last.jobs >= top.jobs;
    const run = series.slice(peak, end + 1);
    if (end - peak - (regained ? 1 : 0) >= MIN_MONTHS_BELOW) {
      const trough = run.reduce((low, m) => (m.jobs < low.jobs ? m : low), here);
      const year = Math.floor(top.month / 12);
      episodes.push({
        key: String(top.month),
        label: regained ? formatYears(year, Math.floor(last.month / 12)) : `${String(year)}–`,
        peak: top,
        trough,
        end: last,
        regained,
        track: run.map((m) => ({
          t: m.month - top.month,
          share: m.jobs / top.jobs - 1,
          jobs: m.jobs,
        })),
        depth: trough.jobs / top.jobs - 1,
      });
    }
    // The month that regained the peak is the next candidate peak.
    peak = regained ? end : peak;
    i = end;
  }
  return { series, episodes };
}

/** "1 month", "77 months". */
export const formatMonths = (n: number): string => `${String(n)} ${n === 1 ? "month" : "months"}`;
