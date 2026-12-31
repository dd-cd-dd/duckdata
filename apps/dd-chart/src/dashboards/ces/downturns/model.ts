import { NONFARM, loadMonthly } from "../data";
import { formatYears } from "../format";

/** A run shorter than this many months below the running peak is a wobble, not a downturn. */
const MIN_MONTHS_BELOW = 6;

/** One month of total nonfarm jobs, seasonally adjusted. */
export interface Month {
  /** Months since January of year 0, so months subtract to a span. */
  readonly month: number;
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
  /** Every month from the peak to the end, both included. */
  readonly track: readonly Month[];
  /** Peak to end, in months. */
  readonly months: number;
  /** Jobs at the trough as a fraction of the peak, less one: −0.063 is 6.3% below it. */
  readonly depth: number;
}

export interface Downturns {
  /** Every month BLS publishes, 1939 on, in order with no gaps. */
  readonly series: readonly Month[];
  readonly episodes: readonly Episode[];
}

/**
 * Every run of at least MIN_MONTHS_BELOW months below the running maximum of seasonally adjusted
 * total nonfarm jobs (unadjusted, every January would be one), as an episode from its peak.
 * Annual figures cannot stand in: peaks and troughs fall between years.
 */
export async function loadDownturns(): Promise<Downturns> {
  const series = (await loadMonthly()).filter((r) => r.code === NONFARM && r.adjusted);
  const episodes: Episode[] = [];
  // The running peak and every month since.
  let track: Month[] = [];
  for (const end of series) {
    const peak = track[0] ?? end;
    track.push(end);
    const regained = end.jobs >= peak.jobs;
    if (!regained && end !== series.at(-1)) continue;
    const months = track.length - 1;
    if (months - (regained ? 1 : 0) >= MIN_MONTHS_BELOW) {
      const trough = track.reduce((low, m) => (m.jobs < low.jobs ? m : low));
      const year = Math.floor(peak.month / 12);
      episodes.push({
        key: String(peak.month),
        label: regained ? formatYears(year, Math.floor(end.month / 12)) : `${String(year)}–`,
        peak,
        trough,
        end,
        regained,
        track,
        months,
        depth: trough.jobs / peak.jobs - 1,
      });
    }
    // The month that regained the peak is the next candidate peak.
    track = [end];
  }
  return { series, episodes };
}
