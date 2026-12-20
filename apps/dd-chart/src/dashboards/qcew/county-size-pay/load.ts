import { palette } from "../../../palette";
import { loadCounties, loadNational, quantile, stateOf } from "../data";

/**
 * The half of the jobs in the fewest, largest counties, and the half spread over all the rest. The
 * two are bins of a county's size, so they take two steps of the sequential scale: dark is larger.
 */
export const COLOURS = {
  big: palette.sequential.discrete(5),
  rest: palette.sequential.discrete(2),
} as const;

/**
 * What the small places far above the line are: QCEW withholds their main employer (the mine, the
 * terminal, the laboratory) to protect it, so the published rows cannot say. In the order they are
 * offered a label.
 */
export const NOTES: ReadonlyMap<string, string> = new Map([
  ["32011", "gold mines"],
  ["02185", "oil fields"],
  ["16023", "national lab"],
  ["35028", "national lab"],
  ["48301", "oil wells"],
  ["22023", "LNG terminals"],
]);

/** One county (or county-equivalent) in the latest annual period, as published. */
export interface County {
  readonly code: string;
  /** "San Mateo County, California". */
  readonly name: string;
  /** "San Mateo, CA": the name without its County/Parish/Borough suffix, and the state's postal code. */
  readonly short: string;
  /** Annual average of the monthly count of filled jobs covered by unemployment insurance. */
  readonly jobs: number;
  /** Average annual pay per job, in nominal dollars. */
  readonly pay: number;
  /** 1 for the county with the most jobs. */
  readonly rank: number;
  /** Pay over what the fitted line expects for a county of this size: 1.2 is 20% above it. */
  readonly vsFit: number;
}

export interface Places {
  readonly year: number;
  /** Every in-US county except each state's "Unknown or undefined" row, most jobs first. */
  readonly counties: readonly County[];
  /** The national total row: every covered job, including those not assigned to a county. */
  readonly us: { readonly jobs: number; readonly pay: number };
  /** Σ jobs over `counties`. */
  readonly placed: number;
  /** The fewest largest counties that together hold at least half of `placed`. */
  readonly half: number;
  /** ln(pay) = intercept + slope · ln(jobs), least squares over the counties; r is its correlation. */
  readonly fit: { readonly slope: number; readonly intercept: number; readonly r: number };
  /** Counties paying more than the US average, and their share of `placed`. */
  readonly above: { readonly count: number; readonly share: number };
  /** The middle county by jobs and by pay. */
  readonly median: { readonly jobs: number; readonly pay: number };
  /** The county the middle job is in, by size and by its county's pay: each splits `placed` in two. */
  readonly jobMedian: { readonly jobs: number; readonly pay: number };
}

const SUFFIX =
  / (County|Parish|Borough|Census Area|City and Borough|Municipality|Planning Region)$/;

/** The value at which the running sum of `weight`, in `value` order, first reaches half its total. */
function weightedMedian(rows: readonly County[], value: (c: County) => number): number {
  const sorted = rows.toSorted((a, b) => value(a) - value(b));
  const total = sorted.reduce((sum, c) => sum + c.jobs, 0);
  let sum = 0;
  for (const c of sorted) if ((sum += c.jobs) >= total / 2) return value(c);
  return Number.NaN;
}

/** The latest year's published county totals, and the national total row of the same year. */
export async function loadPlaces(): Promise<Places> {
  const { latest, rows: national } = await loadNational();
  const nation = national.find((r) => r.year === latest && r.level === "total");
  if (nation === undefined) throw new Error("national_annual has no total row for the latest year");
  const rows = (await loadCounties(latest))
    .flatMap((c) =>
      c.published !== null && c.published.jobs > 0 && c.published.pay > 0
        ? [{ code: c.code, name: c.name, ...c.published }]
        : [],
    )
    .toSorted((a, b) => b.jobs - a.jobs);
  if (rows.length < 2) throw new Error(`county_annual has no county totals for ${String(latest)}`);

  const n = rows.length;
  const xs = rows.map((r) => Math.log(r.jobs));
  const ys = rows.map((r) => Math.log(r.pay));
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0;
  let sxx = 0;
  let syy = 0;
  xs.forEach((x, i) => {
    const dy = (ys[i] ?? my) - my;
    sxy += (x - mx) * dy;
    sxx += (x - mx) ** 2;
    syy += dy ** 2;
  });
  const slope = sxy / sxx;
  const fit = { slope, intercept: my - slope * mx, r: sxy / Math.sqrt(sxx * syy) };

  const counties = rows.map((r, i): County => {
    return {
      code: r.code,
      name: r.name,
      short: `${(r.name.split(", ")[0] ?? r.name).replace(SUFFIX, "")}, ${stateOf(r.code).abbr}`,
      jobs: r.jobs,
      pay: r.pay,
      rank: i + 1,
      vsFit: r.pay / Math.exp(fit.intercept + fit.slope * Math.log(r.jobs)),
    };
  });
  const placed = counties.reduce((sum, c) => sum + c.jobs, 0);
  let half = 0;
  for (let sum = 0; sum < placed / 2; half++) sum += counties[half]?.jobs ?? placed;
  const richer = counties.filter((c) => c.pay > nation.pay);
  return {
    year: nation.year,
    counties,
    us: { jobs: nation.jobs, pay: nation.pay },
    placed,
    half,
    fit,
    above: {
      count: richer.length,
      share: richer.reduce((sum, c) => sum + c.jobs, 0) / placed,
    },
    median: {
      jobs: quantile(
        counties.map((c) => c.jobs),
        0.5,
      ),
      pay: quantile(
        counties.map((c) => c.pay),
        0.5,
      ),
    },
    jobMedian: {
      jobs: weightedMedian(counties, (c) => c.jobs),
      pay: weightedMedian(counties, (c) => c.pay),
    },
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
  places: Places,
  value: (c: County) => number,
  step: number,
): { readonly bins: readonly Bin[]; readonly max: number } {
  const { counties, half, placed } = places;
  const from = Math.floor(Math.log10(Math.min(...counties.map(value))) / step);
  const bins = new Map<number, Omit<Bin, "lo" | "hi">>();
  for (const c of counties) {
    const i = Math.floor(Math.log10(value(c)) / step) - from;
    const bin = bins.get(i) ?? { counties: 0, big: 0, rest: 0, n: 0 };
    const big = c.rank <= half;
    bins.set(i, {
      n: bin.n + 1,
      counties: bin.counties + 1 / counties.length,
      big: bin.big + (big ? c.jobs / placed : 0),
      rest: bin.rest + (big ? 0 : c.jobs / placed),
    });
  }
  const all = Array.from({ length: Math.max(...bins.keys()) + 1 }, (_, i): Bin => ({
    lo: 10 ** ((from + i) * step),
    hi: 10 ** ((from + i + 1) * step),
    ...(bins.get(i) ?? { counties: 0, big: 0, rest: 0, n: 0 }),
  }));
  return { bins: all, max: Math.max(...all.map((b) => Math.max(b.counties, b.big + b.rest))) };
}
