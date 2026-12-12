import { ink, plotly } from "../../../palette";
import { POSTAL, regionOf, type Region } from "../areas";
import { TOTAL, loadStates } from "../data";
import { groupBy } from "../stats";

/**
 * Cool hues for the old industrial regions, warm for the Sun Belt, grey for the territories.
 * Validated together on white (dataviz validate_palette.js, all pairs): worst CVD ΔE 10.6, normal
 * 16.3; the green and orange sit under 3:1 against white, so every line is also in the table view.
 */
export const REGIONS: readonly {
  readonly id: Region;
  readonly label: string;
  readonly colour: string;
}[] = [
  { id: "Northeast", label: "Northeast", colour: plotly.categorical[0] },
  { id: "Midwest", label: "Midwest", colour: plotly.categorical[2] },
  { id: "South", label: "South", colour: plotly.categorical[1] },
  { id: "West", label: "West", colour: plotly.sequential[7] },
  { id: "Territory", label: "Puerto Rico and Virgin Islands", colour: ink.mixed },
];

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
  /** The unit with the most jobs in the first year. */
  readonly leader: StateSeries;
  readonly passings: readonly Passing[];
  /** The smallest of the fifty states and DC in the latest year. */
  readonly smallest: StateSeries;
  /** The first year all fifty states and DC are published. */
  readonly baseYear: number;
  /** Each Census region's jobs in the latest year over its jobs in `baseYear`, fastest first. */
  readonly regionGrowth: readonly { readonly region: Region; readonly growth: number }[];
  /**
   * The lines named at the right edge: the four largest now, the three largest in the first year,
   * the two fastest and the slowest growing of those published since then, and the smallest.
   */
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
    const colour = REGIONS.find((r) => r.id === region)?.colour ?? ink.mixed;
    return first && last ? [{ fips, name, region, colour, points, first, last }] : [];
  });
  states.sort((a, b) => b.last.jobs - a.last.jobs);

  const firstYear = Math.min(...states.map((s) => s.first.year));
  const lastYear = Math.max(...states.map((s) => s.last.year));
  const fromStart = states.filter((s) => s.first.year === firstYear);
  const leader = fromStart.find((s) => s.first.rank === 1);
  const proper = states.filter((s) => s.region !== "Territory" && s.last.year === lastYear);
  const smallest = proper.at(-1);
  const byGrowth = fromStart
    .filter((s) => s.region !== "Territory")
    .toSorted((a, b) => growth(b) - growth(a));
  if (!leader || !smallest) throw new Error("state_annual has no total nonfarm rows");

  const baseYear = Math.max(...proper.map((s) => s.first.year));
  const jobsIn = (s: StateSeries, year: number) => s.points.find((p) => p.year === year)?.jobs ?? 0;
  const regionGrowth = REGIONS.flatMap(({ id: region }) => {
    const members = proper.filter((s) => s.region === region);
    const [then, now] = [baseYear, lastYear].map((y) =>
      members.reduce((t, s) => t + jobsIn(s, y), 0),
    );
    return then && now ? [{ region, growth: now / then }] : [];
  }).toSorted((a, b) => b.growth - a.growth);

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

  const labelled = new Set(
    [
      ...states.slice(0, 4),
      ...fromStart.toSorted((a, b) => a.first.rank - b.first.rank).slice(0, 3),
      ...byGrowth.slice(0, 2),
      ...byGrowth.slice(-1),
      smallest,
    ].map((s) => s.fips),
  );
  return {
    states,
    firstYear,
    lastYear,
    leader,
    passings,
    smallest,
    baseYear,
    regionGrowth,
    labelled,
  };
}
