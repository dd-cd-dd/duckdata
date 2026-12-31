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

/** The year in which `state` went ahead of the first year's leader for good, and the leader's jobs. */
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
  /** The lines named at the right edge: the states now ahead of the first year's leader, then it. */
  readonly labelled: readonly StateSeries[];
}

/** Annual average total nonfarm jobs for every statewide unit and year, ranked within each year. */
export async function loadStateJobs(): Promise<StateJobs> {
  const rows = (await loadStates()).filter((r) => r.code === TOTAL);
  const years = groupBy(rows, (r) => r.year);
  const states = [...groupBy(rows, (r) => r.area)].flatMap(([fips, own]): StateSeries[] => {
    const points = own.map(({ year, jobs }): Point => {
      const all = years.get(year) ?? [];
      return { year, jobs, rank: 1 + all.filter((r) => r.jobs > jobs).length, units: all.length };
    });
    const [row, first, last] = [own[0], points[0], points.at(-1)];
    if (!row || !first || !last) return [];
    const region = regionOf(POSTAL[fips] ?? fips);
    return [{ fips, name: row.name, region, colour: regionColour(region), points, first, last }];
  });
  states.sort((a, b) => b.last.jobs - a.last.jobs);

  const firstYear = Math.min(...years.keys());
  const lastYear = Math.max(...years.keys());
  const leader = states.find((s) => s.first.year === firstYear && s.first.rank === 1);
  if (!leader) throw new Error("state_annual has no total nonfarm rows");

  const lead = new Map(leader.points.map((p) => [p.year, p.jobs]));
  const passings = states.flatMap((state): Passing[] => {
    const behind = state.points.findLastIndex((p) => p.jobs <= (lead.get(p.year) ?? 0));
    const year = behind < 0 ? undefined : state.points[behind + 1]?.year;
    const jobs = year && lead.get(year);
    return year && jobs ? [{ state, year, jobs }] : [];
  });
  const labelled = states.slice(0, states.indexOf(leader) + 1);
  return { states, firstYear, lastYear, passings, labelled };
}
