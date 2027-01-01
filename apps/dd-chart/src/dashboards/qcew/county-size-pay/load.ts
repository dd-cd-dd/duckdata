import { palette } from "../../../palette";
import { loadCounties, loadNational } from "../data";

/**
 * The half of the jobs in the fewest, largest counties, and the half spread over all the rest. The
 * two are bins of a county's size, so they take two steps of the sequential scale: dark is larger.
 */
export const COLOURS = {
  big: palette.sequential.continuous(1.2),
  rest: palette.sequential.continuous(0.6),
} as const;

/**
 * What the small places far above the line are: QCEW withholds their main employer (the mine, the
 * terminal, the laboratory) to protect it, so the published rows cannot say.
 */
export const NOTES: ReadonlyMap<string, string> = new Map([
  ["32011", "gold mines"],
  ["02185", "oil fields"],
  ["16023", "national lab"],
  ["35028", "national lab"],
  ["48301", "oil wells"],
  ["22023", "LNG terminals"],
]);

/** One county (or county-equivalent) in the latest year. */
export interface County {
  readonly code: string;
  /** "San Mateo County, California". */
  readonly name: string;
  /** Annual average of the monthly count of filled jobs covered by unemployment insurance. */
  readonly jobs: number;
  /** Its jobs over those of every county. */
  readonly share: number;
  /** Average annual pay per job, in nominal dollars. */
  readonly pay: number;
  /** 1 for the county with the most jobs. */
  readonly rank: number;
  /** One of the fewest largest counties that together hold at least half of the jobs. */
  readonly big: boolean;
}

export interface Places {
  readonly year: number;
  /** Most jobs first. */
  readonly counties: readonly County[];
  /** Average pay over every covered job, including those not assigned to a county. */
  readonly usPay: number;
  /** The pay expected of a county with this many jobs: least squares on the logs of both. */
  readonly trend: (jobs: number) => number;
}

export async function loadPlaces(): Promise<Places> {
  const { latest, rows: national } = await loadNational();
  const nation = national.find((r) => r.year === latest && r.level === "total");
  if (nation === undefined) throw new Error("national_annual has no total row for the latest year");
  const rows = (await loadCounties(latest))
    .flatMap(({ code, name, published }) =>
      published !== null && published.jobs > 0 ? [{ code, name, ...published }] : [],
    )
    .toSorted((a, b) => b.jobs - a.jobs);

  const mean = (of: (r: { readonly jobs: number; readonly pay: number }) => number): number =>
    rows.reduce((sum, r) => sum + of(r), 0) / rows.length;
  const mx = mean((r) => Math.log(r.jobs));
  const my = mean((r) => Math.log(r.pay));
  const slope =
    mean((r) => (Math.log(r.jobs) - mx) * Math.log(r.pay)) /
    mean((r) => (Math.log(r.jobs) - mx) ** 2);

  const placed = rows.reduce((sum, r) => sum + r.jobs, 0);
  let larger = 0;
  const counties = rows.map((r, i): County => {
    const big = larger < placed / 2;
    larger += r.jobs;
    return { ...r, share: r.jobs / placed, rank: i + 1, big };
  });
  return {
    year: latest,
    counties,
    usPay: nation.pay,
    trend: (jobs) => Math.exp(my + slope * (Math.log(jobs) - mx)),
  };
}

/** One bin of a margin: a range of jobs or pay, with the counties and the jobs in it. */
export interface Bin {
  readonly lo: number;
  readonly hi: number;
  /** Counties in the bin. */
  readonly n: number;
  /** Its share of all counties, and of all their jobs: in the big half's counties and in the rest's. */
  readonly counties: number;
  readonly big: number;
  readonly rest: number;
}

/**
 * The share of counties and the share of jobs in equal steps of log10(value), `step` wide, from the
 * lowest value's bin to the highest's. Each share sums to 1 over the bins, so the two can be drawn
 * on one scale and their areas compared. `max` is the largest of either in any bin.
 */
export function histogram(
  counties: readonly County[],
  value: (c: County) => number,
  step: number,
): {
  readonly bins: readonly Bin[];
  readonly lo: number;
  readonly hi: number;
  readonly max: number;
} {
  const at = counties.map((c) => Math.floor(Math.log10(value(c)) / step));
  const [from, to] = [Math.min(...at), Math.max(...at) + 1];
  const bins = Array.from({ length: to - from }, (_, i): Bin => {
    const inside = counties.filter((_c, j) => at[j] === from + i);
    const jobs = (big: boolean) =>
      inside.reduce((sum, c) => sum + (c.big === big ? c.share : 0), 0);
    return {
      lo: 10 ** ((from + i) * step),
      hi: 10 ** ((from + i + 1) * step),
      n: inside.length,
      counties: inside.length / counties.length,
      big: jobs(true),
      rest: jobs(false),
    };
  });
  return {
    bins,
    lo: 10 ** (from * step),
    hi: 10 ** (to * step),
    max: Math.max(...bins.flatMap((b) => [b.counties, b.big + b.rest])),
  };
}
