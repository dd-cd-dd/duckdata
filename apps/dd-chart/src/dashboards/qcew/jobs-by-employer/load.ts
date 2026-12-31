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

export interface Jobs {
  /** The first month, a January, counted from January of year 0; index i is month first + i. */
  readonly first: number;
  readonly length: number;
  /** Index of the first preliminary month; `length` when none is. */
  readonly preliminary: number;
  /** Jobs in the pay period including the 12th of each month, not seasonally adjusted. */
  readonly series: Readonly<Record<Employer, readonly number[]>>;
  /** Runs of months, inclusive, in which private employers had fewer jobs than a year before. */
  readonly downturns: readonly { readonly from: number; readonly to: number }[];
  /** Federal government's highest month in each census year (years ending in 0). */
  readonly census: readonly number[];
}

/** The total and the four ownership totals of the shared quarterly read, month by month. */
export async function loadJobs(): Promise<Jobs> {
  const rows = (await loadQuarterly()).filter(
    (r) => r.level === "total" || r.level === "ownership_total",
  );
  const quarters = rows.map((r) => r.quarter);
  const start = Math.min(...quarters);
  const first = start * 3;
  const length = (Math.max(...quarters) - start + 1) * 3;
  const months = (employer: Employer) => {
    const jobs = rows.filter((r) => r.ownership === employer).flatMap((r) => r.jobs);
    if (jobs.length !== length)
      throw new Error(`${employer} does not cover every quarter of national_quarterly`);
    return jobs;
  };
  const series = {
    private: months("private"),
    local: months("local"),
    state: months("state"),
    federal: months("federal"),
    all: months("all"),
  };

  const downturns: { from: number; to: number }[] = [];
  series.private.forEach((v, i, jobs) => {
    if (v >= (jobs[i - 12] ?? 0)) return;
    const last = downturns.at(-1);
    if (last?.to === i - 1) last.to = i;
    else downturns.push({ from: i, to: i });
  });
  const census = series.federal.flatMap((_, jan, jobs) => {
    if ((first + jan) % 120 !== 0 || jan + 12 > length) return [];
    const year = jobs.slice(jan, jan + 12);
    return [jan + year.indexOf(Math.max(...year))];
  });
  const preliminary = rows.filter((r) => r.preliminary).map((r) => (r.quarter - start) * 3);
  return {
    first,
    length,
    preliminary: Math.min(length, ...preliminary),
    series,
    downturns,
    census,
  };
}
