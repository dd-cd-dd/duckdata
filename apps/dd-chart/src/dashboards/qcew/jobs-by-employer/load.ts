import { loadQuarterly } from "../data";

/** The four kinds of employer QCEW splits covered jobs into, largest first, and their total. */
export const PANELS = ["private", "local", "state", "federal"] as const;
export const EMPLOYERS = [...PANELS, "all"] as const;
export type Employer = (typeof EMPLOYERS)[number];
export const NAMES: Readonly<Record<Employer, string>> = {
  private: "Private employers",
  local: "Local government",
  state: "State government",
  federal: "Federal government",
  all: "All employers",
};

/** Months either side of the centred 12-month mean. */
export const HALF = 6;

/** One employer's jobs in every month from the first, and its centred 12-month mean. */
interface Series {
  /** Jobs in the pay period including the 12th of each month, not seasonally adjusted. */
  readonly jobs: readonly number[];
  /** The 2×12 centred moving average for months HALF to length − HALF − 1. */
  readonly trend: readonly number[];
}

/** A run of months, inclusive, as indexes from `Jobs.first`. */
interface Spell {
  readonly from: number;
  readonly to: number;
}

export interface Jobs {
  /** The first month, counted from January of year 0; index i is month first + i. */
  readonly first: number;
  readonly length: number;
  /** Index of the first preliminary month; `length` when none is. */
  readonly preliminary: number;
  readonly series: Readonly<Record<Employer, Series>>;
  /** Spells of two months or more in which private employers had fewer jobs than a year before. */
  readonly downturns: readonly Spell[];
  /** Private employers' steepest two-month fall. */
  readonly cliff: Spell;
  /** Local government's May-to-July change every year. */
  readonly summers: readonly {
    readonly may: number;
    readonly jul: number;
    readonly change: number;
  }[];
  /** Federal government's highest month in each census year (years ending in 0). */
  readonly census: readonly number[];
  /** Federal government's highest month in the last two years. */
  readonly recent: number;
}

/** The total and the four ownership totals of the shared quarterly read, month by month. */
export async function loadJobs(): Promise<Jobs> {
  const rows = (await loadQuarterly()).filter(
    (r) => r.level === "total" || r.level === "ownership_total",
  );
  const start = Math.min(...rows.map((r) => r.quarter));
  const length = (Math.max(...rows.map((r) => r.quarter)) - start + 1) * 3;
  const series = (employer: Employer): Series => {
    const own = rows.filter((r) => r.ownership === employer);
    if (own.length * 3 !== length || own.some((r, q) => r.quarter !== start + q))
      throw new Error(`${employer} does not cover every quarter of national_quarterly`);
    const jobs = own.flatMap((r) => r.jobs);
    const trend = jobs.slice(HALF, length - HALF).map((_, k) => {
      const around = jobs.slice(k, k + 2 * HALF + 1);
      const ends = (around[0] ?? 0) + (around[2 * HALF] ?? 0);
      return (around.reduce((a, b) => a + b, 0) - ends / 2) / (2 * HALF);
    });
    return { jobs, trend };
  };
  const s = {
    private: series("private"),
    local: series("local"),
    state: series("state"),
    federal: series("federal"),
    all: series("all"),
  };
  const first = start * 3;
  const months = Array.from({ length }, (_, i) => first + i);
  const at = (v: readonly number[], i: number) => v[i] ?? 0;

  const downturns: Spell[] = [];
  s.private.jobs.forEach((v, i) => {
    const last = downturns.at(-1);
    if (!(v < (s.private.jobs[i - 12] ?? -Infinity))) return;
    if (last?.to === i - 1) downturns[downturns.length - 1] = { from: last.from, to: i };
    else downturns.push({ from: i, to: i });
  });
  const cliff = s.private.jobs.reduce(
    (best, v, i) =>
      i >= 2 &&
      at(s.private.jobs, i - 2) - v > at(s.private.jobs, best.from) - at(s.private.jobs, best.to)
        ? { from: i - 2, to: i }
        : best,
    { from: 0, to: 0 },
  );
  const summers = months.flatMap((m, may) =>
    m % 12 === 4 && may + 2 < length
      ? [{ may, jul: may + 2, change: at(s.local.jobs, may + 2) / at(s.local.jobs, may) - 1 }]
      : [],
  );
  const census = months.flatMap((m, jan) => {
    if (m % 12 !== 0 || Math.floor(m / 12) % 10 !== 0 || jan + 11 >= length) return [];
    const year = s.federal.jobs.slice(jan, jan + 12);
    return [jan + year.indexOf(Math.max(...year))];
  });
  if (summers.length === 0 || census.length === 0)
    throw new Error("The series are too short to hold a May-to-July summer or a census year");
  const tail = s.federal.jobs.slice(Math.max(0, length - 24));
  const preliminary = rows.filter((r) => r.preliminary).map((r) => (r.quarter - start) * 3);
  return {
    first,
    length,
    preliminary: Math.min(length, ...preliminary),
    series: s,
    downturns: downturns.filter((d) => d.to > d.from),
    cliff,
    summers,
    census,
    recent: length - tail.length + tail.indexOf(Math.max(...tail)),
  };
}
