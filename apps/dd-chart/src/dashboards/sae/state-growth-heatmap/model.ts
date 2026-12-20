import { TOTAL, loadStates } from "../data";
import { diverging, type Ends } from "../ui";
import { groupBy, median, ward } from "../stats";

/** One state in one year. */
export interface Cell {
  readonly year: number;
  /** Jobs this year over last year, less one: 0.021 is 2.1% growth. */
  readonly growth: number;
  readonly jobs: number;
  /** Jobs added since the year before (negative for jobs lost). */
  readonly change: number;
  /** 1 for the year's fastest-growing unit, up to `units` of its Year. */
  readonly rank: number;
}

/** One state's row: its cells by year, absent where BLS publishes no year or no year before it. */
export interface State {
  readonly fips: string;
  readonly name: string;
  readonly cells: ReadonlyMap<number, Cell>;
  /** Which of the GROUPS clusters of alike histories it falls in, numbered top to bottom. */
  readonly group: number;
}

/** What every unit did in one year. */
export interface Year {
  readonly year: number;
  readonly units: number;
  readonly median: number;
  /** Units with fewer jobs than the year before. */
  readonly falling: number;
  readonly fastest: { readonly name: string; readonly growth: number };
  readonly slowest: { readonly name: string; readonly growth: number };
}

export interface Heatmap {
  /** Every year from the first with growth to the latest, in order, with no gaps. */
  readonly years: readonly Year[];
  /** Rows top to bottom: alike histories together, the faster-growing end at the top. */
  readonly states: readonly State[];
}

/** Growth is clipped here to order the rows. */
const CLAMP = 0.06;
/** Colour is clearest here. */
const CLEAR = 0.08;
/**
 * Four cells in five are above zero and the rises run further than the falls, so green goes on
 * darkening to +12% where blue stops at −8%; a percentage point is the same step of colour on both
 * sides. Nevada's +40% in 1942 and Alaska's +27% in 1975 take the end colour, so the ordinary −3%
 * to +4% keep visibly different shades.
 */
export const ENDS: Ends = [-1, 1.5];
export const [LOWEST, HIGHEST] = [CLEAR * ENDS[0], CLEAR * ENDS[1]];
export const fill = diverging(CLEAR, ENDS);
/** The dendrogram is cut into this many groups, each drawn as a block of rows. */
const GROUPS = 6;

/**
 * Every unit's growth in total nonfarm jobs each year that follows a published year, its rows
 * ordered by Ward clustering of its growth less the median unit's that year (so the national cycle
 * every state shares does not dominate), clipped to ±CLAMP so one hurricane or pipeline year does
 * not decide a unit's place; distances are mean squared differences over the years both units have.
 */
export async function loadHeatmap(): Promise<Heatmap> {
  const totals = (await loadStates()).filter((r) => r.code === TOTAL);
  const jobsIn = new Map(totals.map((r) => [`${r.area}/${String(r.year)}`, r.jobs]));
  const rows = totals.flatMap((r) => {
    const prior = jobsIn.get(`${r.area}/${String(r.year - 1)}`) ?? 0;
    return prior > 0 ? [{ ...r, prior, growth: r.jobs / prior - 1 }] : [];
  });
  const byYear = groupBy(rows, (r) => r.year);
  const first = Math.min(...byYear.keys());
  const last = Math.max(...byYear.keys());

  const years: Year[] = [];
  const cells = new Map<string, Map<number, Cell>>();
  const names = new Map<string, string>();
  for (let year = first; year <= last; year++) {
    const ranked = (byYear.get(year) ?? []).toSorted((a, b) => b.growth - a.growth);
    const [top, bottom] = [ranked[0], ranked.at(-1)];
    if (top === undefined || bottom === undefined) throw new Error(`No state has ${String(year)}`);
    years.push({
      year,
      units: ranked.length,
      median: median(ranked.map((r) => r.growth)),
      falling: ranked.filter((r) => r.jobs < r.prior).length,
      fastest: { name: top.name, growth: top.growth },
      slowest: { name: bottom.name, growth: bottom.growth },
    });
    ranked.forEach((r, i) => {
      names.set(r.area, r.name);
      const own = cells.get(r.area) ?? new Map<number, Cell>();
      own.set(year, {
        year,
        growth: r.growth,
        jobs: r.jobs,
        change: r.jobs - r.prior,
        rank: i + 1,
      });
      cells.set(r.area, own);
    });
  }

  const fips = [...cells.keys()].sort();
  const profiles = fips.map((f) =>
    years.map((y) => {
      const cell = cells.get(f)?.get(y.year);
      return cell === undefined
        ? Number.NaN
        : Math.max(-CLAMP, Math.min(CLAMP, cell.growth - y.median));
    }),
  );
  const apart = (a: number, b: number): number => {
    let [sum, n] = [0, 0];
    (profiles[a] ?? []).forEach((v, i) => {
      const w = profiles[b]?.[i] ?? Number.NaN;
      if (!Number.isNaN(v) && !Number.isNaN(w)) [sum, n] = [sum + (v - w) ** 2, n + 1];
    });
    return n === 0 ? 0 : sum / n;
  };
  const { order, group } = ward(fips.length, apart, GROUPS);

  // Faster-growing end at the top: compare each half's mean distance from the median.
  const lean = (i: number) => {
    const valid = (profiles[i] ?? []).filter((v) => !Number.isNaN(v));
    return valid.reduce((s, v) => s + v, 0) / Math.max(1, valid.length);
  };
  const half = Math.floor(order.length / 2);
  const upper = order.slice(0, half).reduce((s, i) => s + lean(i), 0);
  const lower = order.slice(-half).reduce((s, i) => s + lean(i), 0);
  // Groups renumbered in the order they appear, so a change of group is a change of number.
  const seen = new Map<number, number>();
  const states = (upper >= lower ? order : order.toReversed()).map((i): State => {
    const f = fips[i] ?? "";
    const raw = group[i] ?? 0;
    if (!seen.has(raw)) seen.set(raw, seen.size);
    return {
      fips: f,
      name: names.get(f) ?? f,
      cells: cells.get(f) ?? new Map(),
      group: seen.get(raw) ?? 0,
    };
  });
  return { years, states };
}
