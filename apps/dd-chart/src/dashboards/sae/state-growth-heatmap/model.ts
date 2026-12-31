import { TOTAL, loadStates, type AreaRow } from "../data";
import { groupBy, median, ward } from "../stats";
import { diverging, type Ends } from "../ui";

/** One state in one year that follows a published year. */
export interface Cell extends AreaRow {
  /** Jobs added since the year before (negative for jobs lost). */
  readonly change: number;
  /** Jobs this year over last year, less one: 0.021 is 2.1% growth. */
  readonly growth: number;
}

/** One state's row: its cells by year, absent where BLS publishes no year or no year before it. */
export interface State {
  readonly fips: string;
  readonly name: string;
  readonly cells: ReadonlyMap<number, Cell>;
  /** Which of the GROUPS clusters of alike histories it falls in, numbered top to bottom. */
  readonly group: number;
}

/** What every state did in one year. */
export interface Year {
  readonly year: number;
  /** Its cells, fastest-growing first. */
  readonly ranked: readonly Cell[];
  readonly median: number;
  /** States with fewer jobs than the year before. */
  readonly falling: number;
}

export interface Heatmap {
  /** Every year with growth, in order. */
  readonly years: readonly Year[];
  /** Rows top to bottom: alike histories together, the faster-growing end at the top. */
  readonly states: readonly State[];
}

/** Growth is clipped here to order the rows. */
const CLAMP = 0.06;
/** The dendrogram is cut into this many groups, each drawn as a block of rows. */
const GROUPS = 6;
/** Colour is clearest here. */
export const CLEAR = 0.08;
/**
 * Four cells in five are above zero and the rises run further than the falls, so green goes on
 * darkening to +12% where blue stops at −8%; a percentage point is the same step of colour on both
 * sides. Nevada's +40% in 1942 and Alaska's +27% in 1975 take the end colour, so the ordinary −3%
 * to +4% keep visibly different shades.
 */
export const ENDS: Ends = [-1, 1.5];
export const fill = diverging(CLEAR, ENDS);

const mean = (values: readonly number[]): number =>
  values.reduce((sum, v) => sum + v, 0) / Math.max(1, values.length);

/**
 * Every state's growth in total nonfarm jobs, its rows ordered by Ward clustering of its growth less
 * the median state's that year (so the national cycle every state shares does not dominate), clipped
 * to ±CLAMP so one hurricane or pipeline year does not decide a state's place; distances are mean
 * squared differences over the years both states have.
 */
export async function loadHeatmap(): Promise<Heatmap> {
  const totals = (await loadStates()).filter((r) => r.code === TOTAL);
  const jobsIn = new Map(totals.map((r) => [`${r.area}/${String(r.year)}`, r.jobs]));
  const cells = totals.flatMap((r): Cell[] => {
    const prior = jobsIn.get(`${r.area}/${String(r.year - 1)}`);
    return prior === undefined
      ? []
      : [{ ...r, change: r.jobs - prior, growth: r.jobs / prior - 1 }];
  });
  const years = [...groupBy(cells, (c) => c.year)].map(([year, all]): Year => ({
    year,
    ranked: all.toSorted((a, b) => b.growth - a.growth),
    median: median(all.map((c) => c.growth)),
    falling: all.filter((c) => c.change < 0).length,
  }));

  const units = [...groupBy(cells, (c) => c.area)].map(([fips, own]) => ({
    fips,
    name: own[0]?.name ?? fips,
    cells: new Map(own.map((c) => [c.year, c])),
  }));
  const profiles = units.map((unit) =>
    years.map(({ year, median }) => {
      const growth = unit.cells.get(year)?.growth ?? Number.NaN;
      return Math.max(-CLAMP, Math.min(CLAMP, growth - median));
    }),
  );
  const known = (values: readonly number[]) => values.filter((v) => !Number.isNaN(v));
  const apart = (a: number, b: number): number =>
    mean(known((profiles[a] ?? []).map((v, i) => (v - (profiles[b]?.[i] ?? Number.NaN)) ** 2)));
  const { order, group } = ward(units.length, apart, GROUPS);

  // Turned so the rows' growth against the median falls from top to bottom.
  const rise = order.reduce(
    (sum, i, at) => sum + mean(known(profiles[i] ?? [])) * (at - (order.length - 1) / 2),
    0,
  );
  const rows = rise > 0 ? order.toReversed() : order;
  // Groups renumbered in the order they appear.
  const groups = [...new Set(rows.map((i) => group[i]))];
  const states = rows.flatMap((i) => {
    const unit = units[i];
    return unit === undefined ? [] : [{ ...unit, group: groups.indexOf(group[i]) }];
  });
  return { years, states };
}
