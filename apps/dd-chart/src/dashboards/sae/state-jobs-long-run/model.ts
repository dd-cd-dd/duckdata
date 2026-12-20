import { POSTAL, regionColour, regionOf, type Region } from "../areas";
import { TOTAL, loadStates } from "../data";
import { groupBy } from "../stats";

export interface Point {
  readonly year: number;
  readonly jobs: number;
  /** 1 for the unit with the most jobs that year, among the `units` that year. */
  readonly rank: number;
  readonly units: number;
}

export interface StateSeries {
  readonly fips: string;
  readonly name: string;
  readonly region: Region;
  readonly colour: string;
  /** Every year the unit is published, ascending and without gaps. */
  readonly points: readonly Point[];
  readonly first: Point;
  readonly last: Point;
}

/** A year in which `state` went from behind the first year's leader to ahead of it, for good. */
export interface Passing {
  readonly state: StateSeries;
  readonly year: number;
  readonly jobs: number;
}

export interface StateJobs {
  /** Largest first in the latest year. */
  readonly states: readonly StateSeries[];
  readonly firstYear: number;
  readonly lastYear: number;
  readonly passings: readonly Passing[];
  /** The lines named at the right edge: the first year's leader and the states that passed it. */
  readonly labelled: ReadonlySet<string>;
}

/** Growth multiple from a unit's first published year to its last. */
export const growth = (s: StateSeries): number => s.last.jobs / s.first.jobs;

/** Annual average total nonfarm jobs for every statewide unit and year, ranked within each year. */
export async function loadStateJobs(): Promise<StateJobs> {
  const rows = (await loadStates()).filter((r) => r.code === TOTAL);
  const ranked = new Map(
    [...groupBy(rows, (r) => r.year).values()].flatMap((year) =>
      year
        .toSorted((a, b) => b.jobs - a.jobs)
        .map((r, i) => [r, { rank: i + 1, units: year.length }] as const),
    ),
  );
  const byFips = new Map<string, { name: string; points: Point[] }>();
  for (const row of rows) {
    const entry = byFips.get(row.area) ?? { name: row.name, points: [] };
    const { rank, units } = ranked.get(row) ?? { rank: 0, units: 0 };
    entry.points.push({ year: row.year, jobs: row.jobs, rank, units });
    byFips.set(row.area, entry);
  }
  const states = [...byFips].flatMap(([fips, { name, points }]): StateSeries[] => {
    const [first, last] = [points.at(0), points.at(-1)];
    const region = regionOf(POSTAL[fips] ?? fips);
    return first && last
      ? [{ fips, name, region, colour: regionColour(region), points, first, last }]
      : [];
  });
  states.sort((a, b) => b.last.jobs - a.last.jobs);

  const firstYear = Math.min(...states.map((s) => s.first.year));
  const lastYear = Math.max(...states.map((s) => s.last.year));
  const leader = states.find((s) => s.first.year === firstYear && s.first.rank === 1);
  if (!leader) throw new Error("state_annual has no total nonfarm rows");

  const lead = new Map(leader.points.map((p) => [p.year, p.jobs]));
  // The year each state last moved from behind the leader to ahead of it, if it is still ahead.
  const passings = states
    .flatMap((state): Passing[] => {
      let passed: Passing | undefined;
      let ahead = true;
      for (const p of state.points) {
        const theirs = lead.get(p.year);
        if (theirs === undefined || state === leader) continue;
        if (p.jobs > theirs && !ahead) passed = { state, year: p.year, jobs: theirs };
        if (p.jobs <= theirs) passed = undefined;
        ahead = p.jobs > theirs;
      }
      return passed ? [passed] : [];
    })
    .toSorted((a, b) => a.year - b.year);

  const labelled = new Set([leader.fips, ...passings.map((p) => p.state.fips)]);
  return {
    states,
    firstYear,
    lastYear,
    passings,
    labelled,
  };
}
