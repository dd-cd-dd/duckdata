import { ink, plotly } from "../../../palette";
import { POSTAL } from "../areas";
import { CONSTRUCTION, SECTORS, isSector, loadStates, type Pay } from "../data";
import { fit, groupBy, median } from "../stats";

/** A state's industry in the latest year with pay, its industry's look, and its pay rank there. */
export interface Point extends Pay {
  readonly fips: string;
  readonly state: string;
  readonly code: string;
  /** The state's two-letter postal code, or its name where the code is not known. */
  readonly postal: string;
  readonly label: string;
  readonly colour: string;
  /** 1 is the best-paid state per hour in this industry. */
  readonly rank: number;
  /** How many states publish pay for this industry. */
  readonly of: number;
}

export interface Industry {
  readonly code: string;
  readonly label: string;
  readonly colour: string;
  /** Its states, best paid per hour first. */
  readonly points: readonly Point[];
  /** Medians across its states (not weighted: BLS publishes no weights for these averages). */
  readonly hours: number;
  readonly hourly: number;
}

export interface Scatter {
  readonly year: number;
  readonly points: readonly Point[];
  /** Worst-paid per hour (median state) first. */
  readonly industries: readonly Industry[];
  /** Every state with at least one point, by name. */
  readonly states: readonly { readonly fips: string; readonly name: string }[];
  /**
   * The states that sit highest and lowest for hourly pay across their industries on average (by
   * rank as a share of the way down each industry's list), among those published in at least half
   * of the industries.
   */
  readonly steady: { readonly high: string; readonly low: string };
  /** Correlation of hours and hourly pay over every point. */
  readonly across: number;
  /** The same after taking each industry's mean out of both: the link inside an industry. */
  readonly within: number;
  /** Shares of the variance of hours and of log hourly pay that each grouping accounts for. */
  readonly explained: {
    readonly industry: { readonly hours: number; readonly pay: number };
    readonly state: { readonly hours: number; readonly pay: number };
  };
}

// Industries keep their colour wherever they sit; the clouds that overlap (trade, education and
// health, other services; manufacturing and construction; finance, professional services and
// information) hold hues that stay apart under colour-vision deficiency. The palette's pale green
// is left unused: it nearly vanishes on white.
const COLOUR: Readonly<Record<string, string>> = {
  [CONSTRUCTION]: plotly.categorical[5],
  "30000000": plotly.categorical[1],
  "40000000": plotly.categorical[0],
  "50000000": plotly.categorical[9],
  "55000000": plotly.categorical[6],
  "60000000": plotly.categorical[3],
  "65000000": plotly.categorical[4],
  "70000000": plotly.categorical[8],
  "80000000": plotly.categorical[2],
};

const mean = (values: readonly number[]): number =>
  values.reduce((sum, v) => sum + v, 0) / values.length;

/** One minus the within-group sum of squares over the total: the share a grouping accounts for. */
function share(points: readonly Point[], group: (p: Point) => string, value: (p: Point) => number) {
  const all = mean(points.map(value));
  const groups = groupBy(points, group);
  const means = new Map([...groups].map(([key, members]) => [key, mean(members.map(value))]));
  let [inside, total] = [0, 0];
  for (const p of points) {
    inside += (value(p) - (means.get(group(p)) ?? all)) ** 2;
    total += (value(p) - all) ** 2;
  }
  return total === 0 ? 0 : 1 - inside / total;
}

/**
 * Every state industry with published pay in the latest year that has any: the ten supersectors,
 * except mining, logging and construction (published as one row for only seven states), with
 * construction alone (43 states) in its place.
 */
export async function loadScatter(): Promise<Scatter> {
  const rows = await loadStates();
  const year = Math.max(...rows.flatMap((r) => (r.pay === undefined ? [] : [r.year])));
  const cells = rows.flatMap(({ year: y, area: fips, name: state, code, pay }) =>
    y === year &&
    pay !== undefined &&
    ((isSector(code) && code !== "15000000") || code === CONSTRUCTION)
      ? [{ fips, state, code, ...pay }]
      : [],
  );
  if (cells.length === 0) throw new Error("state_annual has no state industry with published pay");
  const industries = [...groupBy(cells, (c) => c.code)]
    .map(([code, members]): Industry => {
      const look = {
        label: isSector(code) ? SECTORS[code] : "Construction",
        colour: COLOUR[code] ?? ink.mixed,
      };
      const ranked = members.toSorted((a, b) => b.hourly - a.hourly);
      return {
        code,
        ...look,
        points: ranked.map((c, i) => ({
          ...c,
          ...look,
          postal: POSTAL[c.fips] ?? c.state,
          rank: i + 1,
          of: ranked.length,
        })),
        hours: median(members.map((c) => c.hours)),
        hourly: median(members.map((c) => c.hourly)),
      };
    })
    .toSorted((a, b) => a.hourly - b.hourly);
  const points = industries.flatMap((i) => i.points);
  const centred = industries.flatMap((i) => {
    const [h, e] = [mean(i.points.map((p) => p.hours)), mean(i.points.map((p) => p.hourly))];
    return i.points.map((p): [number, number] => [p.hours - h, p.hourly - e]);
  });
  const byIndustry = (p: Point) => p.code;
  const byState = (p: Point) => p.fips;
  const hours = (p: Point) => p.hours;
  const pay = (p: Point) => Math.log(p.hourly);
  const standing = [...groupBy(points, (p) => p.fips).values()]
    .filter((ps) => ps.length * 2 >= industries.length)
    .map((ps) => ({
      name: ps[0]?.state ?? "",
      place: mean(ps.map((p) => (p.of > 1 ? (p.rank - 1) / (p.of - 1) : 0.5))),
    }))
    .toSorted((a, b) => a.place - b.place);
  return {
    year,
    steady: { high: standing[0]?.name ?? "", low: standing.at(-1)?.name ?? "" },
    points,
    industries,
    states: [...new Map(points.map((p) => [p.fips, p.state]))]
      .map(([fips, name]) => ({ fips, name }))
      .toSorted((a, b) => a.name.localeCompare(b.name)),
    across: fit(points.map((p) => [p.hours, p.hourly])).r,
    within: fit(centred).r,
    explained: {
      industry: { hours: share(points, byIndustry, hours), pay: share(points, byIndustry, pay) },
      state: { hours: share(points, byState, hours), pay: share(points, byState, pay) },
    },
  };
}
